import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.pop("OPENAI_API_KEY", None)
import app as m, quantum

def test_quantum_probs_somam_1():
    r = quantum.pipeline_quantico("Como funciona o Whisper em Python?")
    assert abs(sum(r["intencao"]["probabilidades"].values()) - 1) < 1e-3
    assert abs(sum(r["voz"]["probabilidades"].values()) - 1) < 1e-3
    assert 0.3 <= r["temperatura"]["temperatura"] <= 1.1

def test_grover_amplifica():
    r = quantum.grover_voz("teste", 0)
    assert r["prob_alvo_por_iteracao"][-1] > 0.9

def test_rotas_demo():
    c = m.app.test_client()
    assert c.get("/").status_code == 200
    assert c.post("/api/classico", data={"texto": "Olá"}).get_json()["resposta"]
    d = c.post("/api/quantico", data={"texto": "Explique o algoritmo de Grover"}).get_json()
    assert d["quantico"]["intencao"]["intencao"]
