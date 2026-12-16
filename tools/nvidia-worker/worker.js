// PCB 업체 공시함 - NVIDIA 무료 API 중계 Worker (Cloudflare Workers)
// - NVIDIA API 키는 Worker의 비밀 변수 NVIDIA_API_KEY에만 저장되고, 사이트에는 노출되지 않습니다.
// - 공시함 사이트(github.io)에서 온 요청만 받습니다.
// 배포 방법은 같은 폴더의 README.md를 참고하세요.

const ALLOWED_ORIGINS = [
  "https://mingugim33.github.io",
];

// 사용할 수 있는 모델 (build.nvidia.com 무료 엔드포인트)
const MODELS = {
  "nvidia/nemotron-3.5-super-vl-120b-a12b": true, // 기본: 균형 (3.5 Super)
  "nvidia/nemotron-3.5-lightning-30b-a3b": true,  // 가장 빠름
  "nvidia/nemotron-3-ultra-550b-a55b": true,      // 가장 정확, 느림
};
const DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b";
const NV_URL = "https://integrate.api.nvidia.com/v1/chat/completions";
const MAX_BODY = 400_000;     // 요청 본문 최대 크기(바이트)
const MAX_TOKENS = 2000;      // 답변 최대 길이

function cors(origin) {
  const ok = ALLOWED_ORIGINS.includes(origin);
  return {
    "Access-Control-Allow-Origin": ok ? origin : ALLOWED_ORIGINS[0],
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function json(status, obj, origin) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...cors(origin) },
  });
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors(origin) });
    }
    if (request.method === "GET") {
      return json(200, { ok: true, service: "pcb-registry-nvidia", models: Object.keys(MODELS) }, origin);
    }
    if (request.method !== "POST") {
      return json(405, { error: { message: "POST만 지원해요." } }, origin);
    }
    if (!ALLOWED_ORIGINS.includes(origin)) {
      return json(403, { error: { message: "허용되지 않은 사이트에서 온 요청이에요." } }, origin);
    }
    if (!env.NVIDIA_API_KEY) {
      return json(500, { error: { message: "Worker에 NVIDIA_API_KEY 비밀 변수가 없어요." } }, origin);
    }

    const raw = await request.text();
    if (raw.length > MAX_BODY) {
      return json(413, { error: { message: "질문과 자료가 너무 길어요." } }, origin);
    }
    let body;
    try { body = JSON.parse(raw); } catch (e) {
      return json(400, { error: { message: "요청 형식이 잘못됐어요." } }, origin);
    }

    const model = MODELS[body.model] ? body.model : DEFAULT_MODEL;
    const msgs = Array.isArray(body.messages) ? body.messages : [];
    const clean = msgs
      .filter(m => m && (m.role === "user" || m.role === "assistant") && typeof m.content === "string")
      .slice(-12)
      .map(m => ({ role: m.role, content: m.content }));
    if (!clean.length) {
      return json(400, { error: { message: "질문이 없어요." } }, origin);
    }
    const messages = [];
    if (typeof body.system === "string" && body.system) {
      messages.push({ role: "system", content: body.system });
    }
    messages.push(...clean);

    const upstream = await fetch(NV_URL, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.NVIDIA_API_KEY}`,
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
      },
      body: JSON.stringify({
        model,
        messages,
        max_tokens: MAX_TOKENS,
        temperature: 0.3,
        stream: true,
        // 추론(생각) 과정을 끄고 바로 답하게 해서 속도를 높임
        chat_template_kwargs: { enable_thinking: false },
      }),
    });

    if (!upstream.ok) {
      let detail = "";
      try { detail = (await upstream.text()).slice(0, 300); } catch (e) {}
      return json(upstream.status, { error: { message: `NVIDIA API 오류 ${upstream.status}: ${detail}` } }, origin);
    }

    // NVIDIA의 스트리밍 응답(SSE)을 그대로 사이트로 전달
    return new Response(upstream.body, {
      status: 200,
      headers: {
        "content-type": "text/event-stream; charset=utf-8",
        "cache-control": "no-cache",
        ...cors(origin),
      },
    });
  },
};
