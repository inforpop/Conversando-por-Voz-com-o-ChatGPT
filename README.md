# 🎙️ Conversando por Voz com o ChatGPT Utilizando Whisper (OpenAI) e Python

Dashboard em **Flask** com duas abas, **Computação Clássica** e **Computação Quântica**, pronto para implantação no **Heroku**.

📞 **Meus Contatos:** [www.inforpop.com](https://www.inforpop.com)
📱 WhatsApp: [55 21 99961-8643](https://wa.me/5521999618643)
✉️ Email: inforpop@hotmail.com
🔗 LinkedIn: [Pedro Paulo Ribeiro](https://www.linkedin.com/in/pedro-paulo-ribeiro-pcd-1451498/)

![Qualidade, Agilidade e Simplicidade](static/img/qualidade_diploma.png)

---

## Como funciona

```
🎤 Microfone (navegador, MediaRecorder)
   → Whisper (whisper-1): fala → texto em português
   → ChatGPT (gpt-4o-mini): resposta com histórico da conversa
   → TTS da OpenAI (tts-1): texto → voz MP3
   → 🔊 o navegador toca a resposta
```

### 🖥️ Aba Computação Clássica
Pipeline direto Whisper → ChatGPT → voz, com gráfico de latência por etapa (Whisper, ChatGPT, TTS) a cada fala.

### ⚛️ Aba Computação Quântica
O mesmo pipeline, mas três decisões são tomadas por circuitos quânticos simulados em NumPy (`quantum.py`, sem Qiskit, para manter o slug do Heroku pequeno):

| Circuito | Qubits | O que decide |
|---|---|---|
| Classificador variacional (VQC) com codificação por ângulo e emaranhamento ZZ | 2 | Intenção da fala: Conversa, Pergunta geral, Pedido ou Pergunta técnica, que ajusta o *prompt* do ChatGPT |
| Algoritmo de Grover (2 iterações) | 3 | Qual das 8 vozes do TTS responde |
| Gerador quântico de números aleatórios (Hadamard + medição) | 6 | A temperatura do ChatGPT (0,3 a 1,1) |

O painel mostra as probabilidades |ψ|², as contagens de 1024 *shots*, a amplificação do Grover a cada iteração e a lista de portas aplicadas.

> Sem `OPENAI_API_KEY` o app roda em **modo demonstração** (respostas simuladas, sem áudio), útil para testar o layout e os circuitos quânticos.

## Estrutura

```
├── app.py               # Flask: rotas /, /api/classico, /api/quantico, /api/limpar, /health
├── quantum.py           # simulador de vetor de estado + VQC, Grover e QRNG
├── templates/index.html # dashboard com cabeçalho de contatos e as duas abas
├── static/style.css
├── static/app.js        # gravação de voz, chat e gráficos (Chart.js)
├── static/img/qualidade_diploma.png
├── tests/test_app.py
├── requirements.txt  Procfile  .python-version  .env.example
```

## Rodar localmente

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
set OPENAI_API_KEY=sk-...          # Linux/Mac: export OPENAI_API_KEY=sk-...
python app.py                      # http://localhost:5000
pytest -q                          # testes (pip install pytest)
```

O navegador só libera o microfone em `localhost` ou em **HTTPS** (o Heroku já é HTTPS).

## Implantar no Heroku

```bash
heroku login
heroku create conversando-voz-chatgpt
heroku config:set OPENAI_API_KEY=sk-... SECRET_KEY=uma-chave-secreta
git init && git add . && git commit -m "Conversando por voz com o ChatGPT"
git push heroku main               # ou master
heroku open
```

Variáveis opcionais: `OPENAI_CHAT_MODEL`, `OPENAI_WHISPER_MODEL`, `OPENAI_TTS_MODEL`, `OPENAI_TTS_VOICE`.

**Observações**
- O histórico da conversa fica em memória por sessão. Com vários *dynos* ou workers, use Redis para compartilhar o histórico.
- O Whisper aceita arquivos de até 25 MB (cerca de 10 minutos de fala em WebM/Opus).
- Os modelos Whisper, ChatGPT e TTS são cobrados por uso na conta da OpenAI.

---
© Pedro Paulo Ribeiro · Qualidade · Agilidade · Simplicidade
