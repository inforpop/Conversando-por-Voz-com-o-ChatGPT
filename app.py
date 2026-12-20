"""
Conversando por Voz com o ChatGPT utilizando Whisper (OpenAI) e Python
Dashboard Flask com duas abas: Computação Clássica e Computação Quântica.

Fluxo:  microfone (navegador) -> Whisper (fala->texto) -> ChatGPT (resposta)
        -> TTS da OpenAI (texto->fala) -> áudio tocado no navegador.

Autor: Pedro Paulo Ribeiro — www.inforpop.com
"""
from __future__ import annotations

import base64
import io
import os
import time
import uuid

from flask import Flask, jsonify, render_template, request, session

import quantum

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover
    OpenAI = None

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "troque-esta-chave-no-heroku")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # limite do Whisper: 25 MB

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
WHISPER_MODEL = os.getenv("OPENAI_WHISPER_MODEL", "whisper-1")
TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "tts-1")
TTS_VOICE = os.getenv("OPENAI_TTS_VOICE", "nova")
MAX_HISTORICO = 12

client = OpenAI(api_key=OPENAI_API_KEY) if (OpenAI and OPENAI_API_KEY) else None

SYSTEM_BASE = (
    "Você é um assistente de voz em português do Brasil. Suas respostas serão "
    "convertidas em fala, então evite markdown, listas longas, emojis e código; "
    "prefira frases curtas e naturais."
)

# Histórico em memória por sessão (para produção com vários dynos, use Redis).
HISTORICOS: dict[str, list[dict]] = {}


def _sid() -> str:
    if "sid" not in session:
        session["sid"] = uuid.uuid4().hex
    return session["sid"]


def _historico(aba: str) -> list[dict]:
    return HISTORICOS.setdefault(f"{_sid()}:{aba}", [])


# ------------------------------------------------------------ OpenAI calls
def transcrever(audio_bytes: bytes, filename: str, mimetype: str) -> str:
    if not client:
        return "(modo demonstração) Olá! Como funciona o Whisper da OpenAI?"
    resp = client.audio.transcriptions.create(
        model=WHISPER_MODEL,
        file=(filename, io.BytesIO(audio_bytes), mimetype),
        language="pt",
    )
    return resp.text.strip()


def conversar(mensagens: list[dict], temperatura: float = 0.7) -> str:
    if not client:
        ultima = mensagens[-1]["content"]
        return (f"Modo demonstração: você disse \"{ultima}\". Configure a variável "
                "OPENAI_API_KEY no Heroku para conversar de verdade com o ChatGPT.")
    resp = client.chat.completions.create(
        model=CHAT_MODEL, messages=mensagens, temperature=temperatura, max_tokens=400
    )
    return resp.choices[0].message.content.strip()


def falar(texto: str, voz: str) -> str | None:
    """Retorna o áudio MP3 em base64 (ou None no modo demonstração)."""
    if not client:
        return None
    resp = client.audio.speech.create(model=TTS_MODEL, voice=voz, input=texto[:4000])
    return base64.b64encode(resp.content).decode()


def _entrada_usuario() -> tuple[str, float]:
    """Lê áudio (multipart) ou texto digitado (form/json). Retorna texto e tempo do Whisper."""
    t0 = time.perf_counter()
    if "audio" in request.files:
        f = request.files["audio"]
        dados = f.read()
        if not dados:
            raise ValueError("Áudio vazio.")
        texto = transcrever(dados, f.filename or "fala.webm", f.mimetype or "audio/webm")
        return texto, time.perf_counter() - t0
    texto = (request.form.get("texto") or (request.get_json(silent=True) or {}).get("texto") or "").strip()
    if not texto:
        raise ValueError("Envie um áudio ou digite uma mensagem.")
    return texto, 0.0


# ------------------------------------------------------------------ rotas
@app.route("/")
def index():
    return render_template("index.html", modo_demo=client is None, chat_model=CHAT_MODEL)


@app.route("/health")
def health():
    return jsonify(status="ok", openai=client is not None)


@app.post("/api/classico")
def api_classico():
    try:
        texto, t_whisper = _entrada_usuario()
        hist = _historico("classico")
        hist.append({"role": "user", "content": texto})
        msgs = [{"role": "system", "content": SYSTEM_BASE}] + hist[-MAX_HISTORICO:]

        t1 = time.perf_counter()
        resposta = conversar(msgs)
        t_chat = time.perf_counter() - t1
        hist.append({"role": "assistant", "content": resposta})

        t2 = time.perf_counter()
        audio = falar(resposta, TTS_VOICE)
        t_tts = time.perf_counter() - t2

        return jsonify(
            transcricao=texto, resposta=resposta, audio=audio, voz=TTS_VOICE,
            tempos={"whisper": round(t_whisper, 2), "chatgpt": round(t_chat, 2), "tts": round(t_tts, 2)},
        )
    except Exception as e:  # noqa: BLE001
        return jsonify(erro=str(e)), 400


@app.post("/api/quantico")
def api_quantico():
    try:
        texto, t_whisper = _entrada_usuario()

        tq = time.perf_counter()
        q = quantum.pipeline_quantico(texto)
        t_quant = time.perf_counter() - tq

        hist = _historico("quantico")
        hist.append({"role": "user", "content": texto})
        system = f"{SYSTEM_BASE} Intenção detectada pelo circuito quântico: {q['intencao']['intencao']}. {q['intencao']['instrucao']}"
        msgs = [{"role": "system", "content": system}] + hist[-MAX_HISTORICO:]

        t1 = time.perf_counter()
        resposta = conversar(msgs, temperatura=q["temperatura"]["temperatura"])
        t_chat = time.perf_counter() - t1
        hist.append({"role": "assistant", "content": resposta})

        t2 = time.perf_counter()
        audio = falar(resposta, q["voz"]["voz"])
        t_tts = time.perf_counter() - t2

        return jsonify(
            transcricao=texto, resposta=resposta, audio=audio, quantico=q,
            tempos={"whisper": round(t_whisper, 2), "quantico": round(t_quant, 3),
                    "chatgpt": round(t_chat, 2), "tts": round(t_tts, 2)},
        )
    except Exception as e:  # noqa: BLE001
        return jsonify(erro=str(e)), 400


@app.post("/api/limpar/<aba>")
def limpar(aba):
    if aba in ("classico", "quantico"):
        _historico(aba).clear()
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
