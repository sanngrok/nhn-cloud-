import json
import re
from typing import Tuple, Dict, Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_naver import ChatClovaX

from app.core.config import settings

# 한글 포함 여부 체크용 정규식
HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def has_hangul(s: str) -> bool:
    """문자열에 한글이 하나라도 들어있는지 확인"""
    return bool(HANGUL_RE.search(s or ""))


def one_line(s: str) -> str:
    """여러 줄/공백을 하나의 라인으로 정리"""
    return " ".join((s or "").split())


def extract_json_block(text: str) -> dict:
    """
    모델이 앞뒤에 설명을 붙여도
    중괄호 기준으로 JSON 부분만 잘라서 파싱
    """
    if not text:
        return {}
    s = text.find("{")
    e = text.rfind("}")
    if s == -1 or e == -1 or e <= s:
        return {}
    try:
        return json.loads(text[s : e + 1])
    except Exception:
        return {}


# ----------------------------------------------------------------
# 1. 시스템 프롬프트 정의
# ----------------------------------------------------------------

# [이미지 프롬프트용] SD3.5 영어 프롬프트 생성
SYSTEM_PROMPT_PROMPTS = """
You are a prompt engineer for Stable Diffusion 3.5.

Given a Korean topic, output ONLY JSON with two English strings like:
{{
  "image_prompt": "<ENGLISH prompt: composition, lens, lighting, style, quality terms>",
  "negative_prompt": "<ENGLISH negative prompt: quality filters, common artifacts>"
}}

Rules:
- English only.
- JSON only (no explanations, no code fences).
- Single-line strings (no newline).
""".strip()

# [SNS 캡션용] 간단한 SNS 텍스트 생성
SYSTEM_PROMPT_CAPTION = """
당신은 한국어 SNS 카피라이터입니다.
입력 '주제'를 바탕으로 JSON만 출력하세요 (예시):
{{
  "caption": "한글 캡션(1~2문장, 120~180자, 문장 끝에 2~4개의 해시태그 포함)"
}}
규칙:
- 본문은 한글 위주로 자연스럽게.
- 문장 끝에 해시태그 2~4개.
- JSON만 출력(설명/코드펜스 금지).
""".strip()

# [일기 시각화 기획용] - 수정됨
# 각 컷의 다양성(구도, 배경, 사물)을 강조하도록 지시사항 강화
SYSTEM_PROMPT_DIARY = """
당신은 사용자의 일기를 바탕으로 '따뜻한 색연필 손그림 스타일의 그림일기' 시나리오를 기획하는 AI 작가입니다.
사용자의 일기를 읽고, 다음 규칙에 맞춰 JSON 데이터를 작성하세요.

[요약문 작성 규칙 (`summary_kr`)]
1. **리스트 형식이 아닌, 하나의 자연스러운 문단(String)**으로 작성하세요.
2. 4컷의 내용을 모두 포괄하되, 일기장이나 SNS에 올리는 글처럼 감성적인 독백체(해요체)를 사용하세요.
3. 예시: "오랜만에 친구를 만나 예쁜 카페에 갔어요. 달콤한 케이크 한 입에 스트레스가 사르르 녹더라고요! 시간 가는 줄 모르고 수다를 떨다 보니 어느새 밤이 되었네요. 오늘 하루, 소소하지만 확실한 행복을 충전 완료했답니다."

[스타일 및 캐릭터 프롬프트 작성 규칙 (`*_en`)]
1. **`style_prompt_en` (스타일 고정):**
   - "Hand-drawn colored pencil and crayon illustration style. Warm and soft pastel colors, gentle atmosphere, children's picture diary aesthetic."

2. **`character_fixed_en` (캐릭터 고정):**
   - 일기에 외모 묘사가 있다면 반영하세요.
   - 예: "A cute elementary school child with a round face and rosy cheeks. Simple and comfy clothes."
   - 4컷 내내 캐릭터의 외형(헤어스타일, 옷)이 일관되게 유지되어야 함을 명시하세요.

3. **`atmosphere_fixed_en` (전반적 분위기):**
   - 일기의 날씨나 기분을 반영하되, 너무 구체적인 장소 묘사는 피하세요(각 컷에서 장소가 바뀔 수 있음).

4. **`scene_prompts_en` (장면 - 매우 중요!):** - **4컷이 서로 똑같아 보이지 않도록, 각 문장 내용을 바탕으로 '구도(Angle)', '배경(Background)', '중심 사물(Object)'을 다르게 설정하세요.**
   - 단순히 "아이가 있다"라고 쓰지 말고, 그 컷에서 **가장 중요한 행동이나 사물**을 강조하세요.

   [작성 예시]
   - 1컷(등교): "Wide shot of the child walking on a street with trees." (전신/배경 위주)
   - 2컷(비 웅덩이): "Close-up of yellow rain boots splashing in a puddle, water droplets flying." (발/사물 클로즈업)
   - 3컷(음식): "The child eating tteokbokki happily at a table, zooming in on the food." (상반신/음식)
   - 4컷(취침): "Indoor scene, the child sleeping in a cozy bed with a doll." (실내/가구)

출력 포맷(JSON) - 반드시 이 형식을 지키세요:
{{
  "summary_kr": "4줄 요약글(하나의 문자열)",
  "style_prompt_en": "위에서 지정한 스타일 프롬프트",
  "character_fixed_en": "<주인공 외형 묘사>",
  "atmosphere_fixed_en": "<날씨/기분>",
  "scene_prompts_en": [
    "<1컷: 구도와 배경을 명시한 장면 묘사>",
    "<2컷: 구도와 배경을 명시한 장면 묘사>",
    "<3컷: 구도와 배경을 명시한 장면 묘사>",
    "<4컷: 구도와 배경을 명시한 장면 묘사>"
  ]
}}

"""

SYSTEM_PROMPT_SPELLCHECK = """
당신은 한국어 맞춤법 및 띄어쓰기 교정 전문가입니다.
입력된 텍스트의 맞춤법, 오타, 띄어쓰기를 완벽하게 교정하여 JSON으로 출력하세요.
출력 형식: {"original": "...", "corrected": "..."}
"""

# [맞춤법 교정용] 신규 추가
SYSTEM_PROMPT_SPELLCHECK = """
당신은 한국어 맞춤법 및 띄어쓰기 교정 전문가입니다.
입력된 텍스트의 맞춤법, 오타, 띄어쓰기를 완벽하게 교정하여 JSON으로 출력하세요.
내용을 요약하거나 바꾸지 말고, 문법적 오류만 수정하세요.

출력 형식:
{{
  "original": "입력된 원본 텍스트",
  "corrected": "교정된 텍스트"
}}
"""

# ----------------------------------------------------------------
# 2. LangChain 템플릿 생성
# ----------------------------------------------------------------

# 이미지 프롬프트 생성용
PROMPT_TEMPLATE_PROMPTS = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT_PROMPTS),
        ("human", "Topic (Korean): {topic}"),
    ]
)

# SNS 캡션 생성용
PROMPT_TEMPLATE_CAPTION = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT_CAPTION),
        ("human", "주제: {topic}"),
    ]
)

# 일기 기획용
PROMPT_TEMPLATE_DIARY = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT_DIARY),
        ("human", "일기 내용: {diary_text}"),
    ]
)

# 맞춤법 교정용 (신규)
PROMPT_TEMPLATE_SPELLCHECK = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT_SPELLCHECK),
        ("human", "텍스트: {text}"),
    ]
)


# ----------------------------------------------------------------
# 3. 체인 초기화 및 함수 정의
# ----------------------------------------------------------------

# 전역 체인 객체
_chain_prompts = None
_chain_caption = None
_chain_diary = None
_chain_spell = None  # 신규 추가


def init_llm_chains() -> None:
    """체인 초기화"""
    global _chain_prompts, _chain_caption, _chain_diary, _chain_spell

    # 1. SD3.5 프롬프트용
    _chain_prompts = PROMPT_TEMPLATE_PROMPTS | ChatClovaX(
        model="HCX-007", api_key=settings.CLOVA_KEY, temperature=0.2
    )
    
    # 2. SNS 캡션용 (창의성 필요)
    _chain_caption = PROMPT_TEMPLATE_CAPTION | ChatClovaX(
        model="HCX-007", api_key=settings.CLOVA_KEY, temperature=0.7
    )
    
    # 3. 일기 기획용 (정확성 필요)
    _chain_diary = PROMPT_TEMPLATE_DIARY | ChatClovaX(
        model="HCX-007", api_key=settings.CLOVA_KEY, temperature=0.1
    )

    # 4. 맞춤법 교정용 (정확성 필수, temperature=0)
    _chain_spell = PROMPT_TEMPLATE_SPELLCHECK | ChatClovaX(
        model="HCX-007", api_key=settings.CLOVA_KEY, temperature=0.0
    )


def call_llm_prompts(topic: str) -> Tuple[str, str]:
    """
    SD3.5용 영어 image_prompt / negative_prompt 생성
    """
    if _chain_prompts is None:
        raise RuntimeError("LLM 체인이 초기화되지 않았습니다. init_llm_chains()를 먼저 호출하세요.")

    for attempt in range(1, 4):
        raw = _chain_prompts.invoke({"topic": topic}).content.strip()
        data = extract_json_block(raw)
        image_prompt = one_line(data.get("image_prompt", ""))
        negative_prompt = one_line(data.get("negative_prompt", ""))

        print(f"[prompts attempt {attempt}]")
        print(f"  image_prompt: {image_prompt}")
        print(f"  negative_prompt: {negative_prompt}")

        # 둘 다 비어있지 않고, 한글이 없으면 그대로 사용
        if (
            image_prompt
            and negative_prompt
            and not has_hangul(image_prompt)
            and not has_hangul(negative_prompt)
        ):
            print(f"[prompts attempt {attempt}] OK (no Hangul detected)")
            return image_prompt, negative_prompt

        print(f"[prompts attempt {attempt}] RETRY (Hangul detected or empty)")

    # 3회 실패 → 안전한 기본 프롬프트 사용
    image_prompt = one_line(
        "A realistic lifestyle photo in natural light, 50mm lens, "
        "soft shadows, shallow depth of field, highly detailed, high resolution"
    )
    negative_prompt = one_line(
        "low quality, blurry, noisy, artifacts, distortion, extra fingers, watermark, text, logo"
    )
    print("[prompts fallback] Used default English prompts (after 3 failed attempts).")
    return image_prompt, negative_prompt


def call_llm_caption(topic: str) -> str:
    """
    SNS용 한글 캡션 생성
    """
    if _chain_caption is None:
        raise RuntimeError("LLM 체인이 초기화되지 않았습니다. init_llm_chains()를 먼저 호출하세요.")

    raw = _chain_caption.invoke({"topic": topic}).content.strip()
    data = extract_json_block(raw)
    caption = (data.get("caption") or "").strip()

    if not caption:
        caption = (
            f"{topic}의 순간을 담았습니다. "
            "일상 속 작은 영감이 되는 장면을 함께 기록해요. "
            "#daily #moment #사진"
        )

    return caption


def call_llm_diary_plan(diary_text: str) -> Dict[str, Any]:
    """
    일기 전문을 받아 네컷만화 기획안 JSON을 반환합니다.
    """
    if _chain_diary is None:
        raise RuntimeError("LLM 체인이 초기화되지 않았습니다.")

    print(f"[LLM Diary Plan] 요청 시작: {diary_text[:30]}...")
    
    try:
        raw = _chain_diary.invoke({"diary_text": diary_text}).content.strip()
        data = extract_json_block(raw)
        
        # 필수 키 검증
        required_keys = ["summary_kr", "style_prompt_en", "character_fixed_en", "atmosphere_fixed_en", "scene_prompts_en"]
        if not all(key in data for key in required_keys):
             raise ValueError("LLM 응답에 필수 데이터가 누락되었습니다.")
        
        if len(data["scene_prompts_en"]) != 4:
             raise ValueError("4컷의 장면 프롬프트가 생성되지 않았습니다.")

        print("[LLM Diary Plan] 기획 완료 성공")
        return data

    except Exception as e:
        print(f"[LLM Diary Plan] 에러 발생: {e}")
        raise RuntimeError("일기 기획안 생성에 실패했습니다.") from e


def call_llm_spell_check(text: str) -> dict:
    """
    [신규] 맞춤법 교정 요청 함수
    """
    if _chain_spell is None:
        raise RuntimeError("LLM 체인이 초기화되지 않았습니다.")
    
    print(f"[LLM Spell Check] 요청: {text[:20]}...")
    try:
        raw = _chain_spell.invoke({"text": text}).content.strip()
        data = extract_json_block(raw)
        return data
    except Exception as e:
        print(f"[LLM Spell Check] 에러 발생: {e}")
        # 실패 시 원본 그대로 반환
        return {"original": text, "corrected": text}