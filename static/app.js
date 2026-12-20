// Conversando por Voz com o ChatGPT — front-end (gravação, envio e gráficos)

// ---------- abas ----------
document.querySelectorAll('.aba').forEach(btn => btn.addEventListener('click', () => {
  document.querySelectorAll('.aba').forEach(b => b.classList.remove('ativa'));
  document.querySelectorAll('.painel').forEach(p => p.classList.remove('ativo'));
  btn.classList.add('ativa');
  document.getElementById(btn.dataset.aba).classList.add('ativo');
}));

// ---------- gráficos ----------
const corTexto = '#c9d4ea', corGrade = '#24345a';
Chart.defaults.color = corTexto;
const eixo = { grid: { color: corGrade } };

const grafClassico = new Chart(document.getElementById('graf-classico'), {
  type: 'bar',
  data: { labels: [], datasets: [
    { label: 'Whisper', data: [], backgroundColor: '#2f80ed' },
    { label: 'ChatGPT', data: [], backgroundColor: '#27ae60' },
    { label: 'TTS', data: [], backgroundColor: '#f2994a' }] },
  options: { responsive: true, scales: { x: { stacked: true, ...eixo }, y: { stacked: true, ...eixo, title: { display: true, text: 'segundos' } } } }
});

const grafIntencao = new Chart(document.getElementById('graf-intencao'), {
  type: 'bar',
  data: { labels: ['Conversa / Saudação', 'Pergunta geral', 'Pedido / Comando', 'Pergunta técnica'],
          datasets: [{ label: 'Probabilidade |ψ|²', data: [0, 0, 0, 0], backgroundColor: '#9b51e0' }] },
  options: { indexAxis: 'y', responsive: true, scales: { x: { min: 0, max: 1, ...eixo }, y: eixo }, plugins: { legend: { display: false } } }
});

const grafGrover = new Chart(document.getElementById('graf-grover'), {
  type: 'bar',
  data: { labels: ['alloy', 'ash', 'coral', 'echo', 'fable', 'nova', 'onyx', 'shimmer'],
          datasets: [{ label: 'Probabilidade após Grover', data: Array(8).fill(0), backgroundColor: '#56ccf2' }] },
  options: { responsive: true, scales: { y: { min: 0, max: 1, ...eixo }, x: eixo }, plugins: { legend: { display: false } } }
});

// ---------- chat ----------
function addMsg(aba, quem, texto, audioB64, meta) {
  const chat = document.getElementById('chat-' + aba);
  const div = document.createElement('div');
  div.className = 'msg ' + quem;
  div.textContent = texto;
  if (audioB64) {
    const a = document.createElement('audio');
    a.controls = true; a.src = 'data:audio/mpeg;base64,' + audioB64;
    div.appendChild(a);
    a.play().catch(() => {});
  }
  if (meta) { const m = document.createElement('span'); m.className = 'meta'; m.textContent = meta; div.appendChild(m); }
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

function setStatus(aba, t) { document.getElementById('status-' + aba).textContent = t; }

async function enviar(aba, formData) {
  setStatus(aba, '⏳ Processando: Whisper → ' + (aba === 'quantico' ? 'circuito quântico → ' : '') + 'ChatGPT → voz…');
  try {
    const r = await fetch('/api/' + aba, { method: 'POST', body: formData });
    const d = await r.json();
    if (!r.ok || d.erro) throw new Error(d.erro || 'Falha na requisição');
    addMsg(aba, 'user', d.transcricao);
    const t = d.tempos;
    let meta = `Whisper ${t.whisper}s · ChatGPT ${t.chatgpt}s · TTS ${t.tts}s`;
    if (aba === 'quantico') {
      const q = d.quantico;
      meta = `Intenção: ${q.intencao.intencao} · voz ${q.voz.voz} · temp ${q.temperatura.temperatura} · ` + meta;
      atualizarQuantico(q);
    } else {
      const n = grafClassico.data.labels.length + 1;
      grafClassico.data.labels.push('#' + n);
      grafClassico.data.datasets[0].data.push(t.whisper);
      grafClassico.data.datasets[1].data.push(t.chatgpt);
      grafClassico.data.datasets[2].data.push(t.tts);
      grafClassico.update();
    }
    addMsg(aba, 'bot', d.resposta, d.audio, meta);
    setStatus(aba, '✅ Pronto. Fale de novo quando quiser.');
  } catch (e) {
    setStatus(aba, '❌ ' + e.message);
  }
}

function atualizarQuantico(q) {
  document.getElementById('k-intencao').textContent = q.intencao.intencao;
  document.getElementById('k-voz').textContent = q.voz.voz;
  document.getElementById('k-temp').textContent = q.temperatura.temperatura + '  (' + q.temperatura.bits + ')';
  grafIntencao.data.datasets[0].data = Object.values(q.intencao.probabilidades);
  grafIntencao.update();
  grafGrover.data.datasets[0].data = Object.values(q.voz.probabilidades);
  grafGrover.update();
  document.getElementById('circuito').textContent =
    'VQC intenção:  ' + q.intencao.circuito.join(' → ') +
    '\nContagens (1024 shots): ' + JSON.stringify(q.intencao.contagens) +
    '\n\nGrover voz:  ' + q.voz.circuito.join(' → ') +
    '\nAlvo ' + q.voz.alvo + ' · P(alvo) por iteração: ' + q.voz.prob_alvo_por_iteracao.join(' → ') +
    '\n\nQRNG temperatura: H⊗6 → medida |' + q.temperatura.bits + '> → ' + q.temperatura.temperatura;
}

// ---------- texto digitado ----------
document.querySelectorAll('.texto').forEach(inp => inp.addEventListener('keydown', e => {
  if (e.key === 'Enter' && inp.value.trim()) {
    const fd = new FormData(); fd.append('texto', inp.value.trim());
    inp.value = '';
    enviar(inp.dataset.aba, fd);
  }
}));

// ---------- limpar ----------
document.querySelectorAll('.limpar').forEach(b => b.addEventListener('click', async () => {
  await fetch('/api/limpar/' + b.dataset.aba, { method: 'POST' });
  document.getElementById('chat-' + b.dataset.aba).innerHTML = '';
  setStatus(b.dataset.aba, '🆕 Nova conversa iniciada.');
}));

// ---------- gravação de voz ----------
let gravador = null, pedacos = [], abaGravando = null;

function tipoAudio() {
  const tipos = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'];
  return tipos.find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || '';
}

document.querySelectorAll('.mic').forEach(btn => btn.addEventListener('click', async () => {
  const aba = btn.dataset.aba;
  if (gravador && gravador.state === 'recording') {
    gravador.stop();
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = tipoAudio();
    gravador = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    pedacos = []; abaGravando = aba;
    gravador.ondataavailable = e => e.data.size && pedacos.push(e.data);
    gravador.onstop = () => {
      stream.getTracks().forEach(t => t.stop());
      btn.classList.remove('gravando'); btn.textContent = '🎤 Falar';
      const tipo = gravador.mimeType || 'audio/webm';
      const ext = tipo.includes('mp4') ? 'mp4' : tipo.includes('ogg') ? 'ogg' : 'webm';
      const blob = new Blob(pedacos, { type: tipo });
      const fd = new FormData(); fd.append('audio', blob, 'fala.' + ext);
      enviar(abaGravando, fd);
    };
    gravador.start();
    btn.classList.add('gravando'); btn.textContent = '⏹️ Enviar';
    setStatus(aba, '🔴 Gravando… clique em ⏹️ Enviar quando terminar.');
  } catch (e) {
    setStatus(aba, '❌ Não foi possível acessar o microfone: ' + e.message);
  }
}));
