"""
quantum.py — Simulador quântico (vetor de estado) em NumPy puro.

Usado na aba "Computação Quântica" para:
  1. Classificar a intenção da fala transcrita pelo Whisper com um
     circuito quântico variacional (VQC) de 2 qubits -> 4 intenções.
  2. Escolher a voz da resposta (TTS) com o algoritmo de Grover
     em 3 qubits (8 vozes possíveis).
  3. Gerar a temperatura do ChatGPT com um gerador quântico de
     números aleatórios (Hadamard + medição).

Sem dependências pesadas (Qiskit não é necessário), o que mantém o
slug do Heroku pequeno.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata

import numpy as np

# ---------------------------------------------------------------- portas
I2 = np.eye(2, dtype=complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / math.sqrt(2)
X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.array([[1, 0], [0, -1]], dtype=complex)


def ry(theta: float) -> np.ndarray:
    c, s = math.cos(theta / 2), math.sin(theta / 2)
    return np.array([[c, -s], [s, c]], dtype=complex)


def rz(theta: float) -> np.ndarray:
    return np.array([[np.exp(-1j * theta / 2), 0], [0, np.exp(1j * theta / 2)]], dtype=complex)


class QuantumCircuit:
    """Circuito mínimo com vetor de estado. Qubit 0 é o mais significativo."""

    def __init__(self, n: int):
        self.n = n
        self.state = np.zeros(2 ** n, dtype=complex)
        self.state[0] = 1.0
        self.ops: list[str] = []

    def _apply_1q(self, gate: np.ndarray, q: int, label: str):
        full = np.array([[1]], dtype=complex)
        for i in range(self.n):
            full = np.kron(full, gate if i == q else I2)
        self.state = full @ self.state
        self.ops.append(f"{label}(q{q})")
        return self

    def h(self, q):
        return self._apply_1q(H, q, "H")

    def x(self, q):
        return self._apply_1q(X, q, "X")

    def ry(self, theta, q):
        return self._apply_1q(ry(theta), q, f"RY({theta:.2f})")

    def rz(self, theta, q):
        return self._apply_1q(rz(theta), q, f"RZ({theta:.2f})")

    def cx(self, c: int, t: int):
        new = self.state.copy()
        for idx in range(2 ** self.n):
            if (idx >> (self.n - 1 - c)) & 1:
                flipped = idx ^ (1 << (self.n - 1 - t))
                new[flipped] = self.state[idx]
        self.state = new
        self.ops.append(f"CX(q{c}->q{t})")
        return self

    def phase_flip(self, target: int, label: str = "Oráculo"):
        self.state[target] *= -1
        self.ops.append(f"{label}(|{target:0{self.n}b}>)")
        return self

    def diffusion(self):
        s = np.full(2 ** self.n, 1 / math.sqrt(2 ** self.n), dtype=complex)
        self.state = 2 * s * (s.conj() @ self.state) - self.state
        self.ops.append("Difusão")
        return self

    def probabilities(self) -> np.ndarray:
        return np.abs(self.state) ** 2

    def measure(self, shots: int = 1024, seed: int | None = None) -> dict[str, int]:
        rng = np.random.default_rng(seed)
        p = self.probabilities()
        p = p / p.sum()
        outcomes = rng.choice(len(p), size=shots, p=p)
        counts = np.bincount(outcomes, minlength=len(p))
        return {f"{i:0{self.n}b}": int(c) for i, c in enumerate(counts)}


# ------------------------------------------------------- utilidades texto
def _norm(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt.lower())
    return "".join(c for c in txt if not unicodedata.combining(c))


PERGUNTA = ["?", "como", "qual", "quais", "quando", "onde", "por que", "porque", "quem", "quanto", "o que", "sera"]
COMANDO = ["faca", "crie", "escreva", "liste", "explique", "mostre", "calcule", "traduza", "resuma", "gere", "me de", "me diga"]
SAUDACAO = ["oi", "ola", "bom dia", "boa tarde", "boa noite", "tudo bem", "obrigado", "obrigada", "valeu", "tchau"]
TECNICO = ["python", "flask", "whisper", "chatgpt", "openai", "api", "dados", "quantic", "qubit", "algoritmo",
           "codigo", "heroku", "machine learning", "rede neural", "ia", "inteligencia artificial", "sql"]

INTENCOES = [
    ("Conversa / Saudação", "Responda de forma calorosa, curta e natural, como numa conversa por telefone."),
    ("Pergunta geral", "Responda de forma direta e clara, em até 4 frases, pois a resposta será falada."),
    ("Pedido / Comando", "Execute o pedido de forma objetiva, com passos curtos que soem bem em voz alta."),
    ("Pergunta técnica", "Explique o conceito técnico com precisão e um exemplo simples, em linguagem falada."),
]

VOZES = ["alloy", "ash", "coral", "echo", "fable", "nova", "onyx", "shimmer"]


def extrair_features(texto: str) -> dict[str, float]:
    t = _norm(texto)
    palavras = max(len(t.split()), 1)

    def achou(k):
        return k in t if not k[0].isalnum() else re.search(r"\b" + re.escape(k), t) is not None

    def score(lista):
        return min(0.75 * sum(1 for k in lista if achou(k)), 1.0)

    return {
        "pergunta": score(PERGUNTA),
        "comando": score(COMANDO),
        "saudacao": score(SAUDACAO),
        "tecnico": score(TECNICO),
        "tamanho": min(palavras / 30.0, 1.0),
    }


# ------------------------------------------------ 1) VQC de intenção
def classificar_intencao(texto: str, shots: int = 1024) -> dict:
    """
    Codificação por ângulo em 2 qubits:
      q0 <- "é pergunta/pedido?"   (bit alto)
      q1 <- "é técnico/comando?"   (bit baixo)
    Estados: |00> conversa, |01> pergunta geral, |10> comando, |11> técnica
    """
    f = extrair_features(texto)
    # q0 = conteúdo substantivo (pergunta, comando, técnico) contra saudação
    a0 = math.pi * (0.15 + 0.7 * max(f["comando"], f["tecnico"], 0.6 * f["tamanho"]) - 0.4 * f["saudacao"])
    # q1 = interrogativo/técnico
    a1 = math.pi * (0.15 + 0.7 * max(f["pergunta"], f["tecnico"]) - 0.3 * f["comando"] * (1 - f["tecnico"]) - 0.6 * f["saudacao"])
    a0 = float(np.clip(a0, 0.05, math.pi - 0.05))
    a1 = float(np.clip(a1, 0.05, math.pi - 0.05))

    qc = QuantumCircuit(2)
    qc.ry(a0, 0).ry(a1, 1)
    # camada de emaranhamento ZZ (CX-RZ-CX): adiciona fase de correlação
    qc.cx(0, 1)
    qc.rz(0.5 * math.pi * f["tecnico"], 1)
    qc.cx(0, 1)
    probs = qc.probabilities()
    idx = int(np.argmax(probs))
    seed = int(hashlib.sha256(texto.encode()).hexdigest()[:8], 16)
    return {
        "intencao": INTENCOES[idx][0],
        "instrucao": INTENCOES[idx][1],
        "indice": idx,
        "probabilidades": {INTENCOES[i][0]: round(float(p), 4) for i, p in enumerate(probs)},
        "contagens": qc.measure(shots, seed=seed),
        "features": {k: round(v, 3) for k, v in f.items()},
        "circuito": qc.ops,
    }


# ------------------------------------------------ 2) Grover para a voz
def grover_voz(texto: str, intencao_idx: int) -> dict:
    """Marca uma voz alvo (derivada do texto + intenção) e a amplifica com Grover."""
    n = 3
    alvo = (int(hashlib.md5(texto.encode()).hexdigest(), 16) + intencao_idx) % (2 ** n)
    qc = QuantumCircuit(n)
    for q in range(n):
        qc.h(q)
    iteracoes = int(round(math.pi / 4 * math.sqrt(2 ** n)))   # = 2 para 8 estados
    historico = [qc.probabilities()[alvo]]
    for _ in range(iteracoes):
        qc.phase_flip(alvo)
        qc.diffusion()
        historico.append(qc.probabilities()[alvo])
    probs = qc.probabilities()
    escolhido = int(np.argmax(probs))
    return {
        "voz": VOZES[escolhido],
        "alvo": f"|{alvo:03b}>",
        "iteracoes": iteracoes,
        "prob_alvo_por_iteracao": [round(float(p), 4) for p in historico],
        "probabilidades": {VOZES[i]: round(float(p), 4) for i, p in enumerate(probs)},
        "circuito": qc.ops,
    }


# ------------------------------------------------ 3) QRNG temperatura
def temperatura_quantica(bits: int = 6, seed: int | None = None) -> dict:
    qc = QuantumCircuit(bits)
    for q in range(bits):
        qc.h(q)
    medida = next(k for k, v in qc.measure(1, seed=seed).items() if v)
    valor = int(medida, 2) / (2 ** bits - 1)
    temp = round(0.3 + 0.8 * valor, 2)               # entre 0.3 e 1.1
    return {"bits": medida, "temperatura": temp}


def pipeline_quantico(texto: str) -> dict:
    intent = classificar_intencao(texto)
    voz = grover_voz(texto, intent["indice"])
    temp = temperatura_quantica()
    return {"intencao": intent, "voz": voz, "temperatura": temp}
