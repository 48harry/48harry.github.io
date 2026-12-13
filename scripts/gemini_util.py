"""뉴스레터와 아티클 초안 스크립트가 같이 쓰는 Gemini 호출 (재시도 + 모델 폴백)"""
import logging
import os
import time
from google import genai
from google.genai import errors, types

log = logging.getLogger(__name__)

# 기본 모델이 과부하(503)/한도초과(429)/없음(404)이면 API가 알려주는 다른 flash 모델로 넘어감
PRIMARY_MODEL = "gemini-3.8-flash"
RETRYABLE = {429, 500, 503, 504}
SKIP_WORDS = ("preview", "exp", "image", "tts", "audio", "live", "embedding", "thinking")


def make_client(timeout_ms=120_000):
    # timeout은 밀리초 단위(기본 요청당 2분). SDK 자체 재시도는 끄고 call_gemini에서 직접 재시도
    return genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)),
    )


def fallback_models(client, limit=3):
    """이 API 키로 쓸 수 있는 텍스트용 flash 모델을 최신 버전 순으로 반환"""
    try:
        names = [
            m.name.removeprefix("models/")
            for m in client.models.list()
            if "generateContent" in (m.supported_actions or [])
        ]
    except Exception as e:
        log.warning(f"      모델 목록 조회 실패: {e}")
        return []
    flash = sorted(
        (n for n in names if "flash" in n and n != PRIMARY_MODEL and not any(w in n for w in SKIP_WORDS)),
        reverse=True,
    )
    log.info(f"      대체 후보: {flash[:limit]}")
    return flash[:limit]


def call_gemini(client, prompt, config=None, attempts_per_model=3):
    last_error = None
    models = [PRIMARY_MODEL]
    tried_listing = False
    while models:
        model = models.pop(0)
        for attempt in range(1, attempts_per_model + 1):
            try:
                log.info(f"      {model} 시도 {attempt}/{attempts_per_model}")
                text = client.models.generate_content(model=model, contents=prompt, config=config).text
                if text and text.strip():
                    return text.strip()
                last_error = RuntimeError(f"{model}: 빈 응답")
            except errors.APIError as e:
                last_error = e
                log.warning(f"      → {e.code} {e.status}")
                if e.code not in RETRYABLE:
                    break  # 404 등은 재시도해도 소용없음 → 다음 모델
            except Exception as e:  # 타임아웃 등 네트워크 오류
                last_error = e
                log.warning(f"      → {type(e).__name__}: {e}")
            if attempt < attempts_per_model:
                time.sleep(15 * attempt)
        if not models and not tried_listing:
            tried_listing = True
            models = fallback_models(client)
    raise RuntimeError(f"모든 Gemini 모델 실패: {last_error}")
