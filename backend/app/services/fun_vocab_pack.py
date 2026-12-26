"""Interest-area vocabulary packs & humorous micro-stories for FlashCard Fun Play."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

import httpx

FUN_TOPIC_PRESETS: List[Dict[str, str]] = [
    {"id": "ai-tech", "label": "AI & Tech"},
    {"id": "finance", "label": "Finance & Business"},
    {"id": "movies-gaming", "label": "Movies & Gaming"},
    {"id": "food-travel", "label": "Food & Travel"},
    {"id": "health", "label": "Health & Medicine"},
    {"id": "sports", "label": "Sports & Fitness"},
    {"id": "campus", "label": "Campus & Career"},
    {"id": "space-nature", "label": "Space & Nature"},
]

CURATED_PACKS: Dict[str, Dict[str, Any]] = {
    "ai-tech": {
        "topic": "AI & Tech",
        "keywords": ["ai", "tech", "technology", "computer", "coding", "software", "robot", "digital", "cyber", "internet"],
        "words": [
            {"word": "algorithm", "phonetic": "/ˈælɡərɪðəm/", "pos": "n.", "meaning": "算法；计算程序", "meaning_en": "a step-by-step procedure for solving a problem", "sentence": "The recommendation algorithm knows my midnight snack cravings better than I do."},
            {"word": "automate", "phonetic": "/ˈɔːtəmeɪt/", "pos": "v.", "meaning": "使自动化", "meaning_en": "to convert a process to operate automatically", "sentence": "He tried to automate his morning alarm, and ended up waking the whole dorm."},
            {"word": "prototype", "phonetic": "/ˈprəʊtətaɪp/", "pos": "n.", "meaning": "原型；雏形", "meaning_en": "an early sample or model built to test a concept", "sentence": "Our first robot prototype could only spin in circles and apologize."},
            {"word": "scalable", "phonetic": "/ˈskeɪləbl/", "pos": "adj.", "meaning": "可扩展的", "meaning_en": "able to grow smoothly under heavier workload", "sentence": "A truly scalable app survives when ten thousand students log in before finals."},
            {"word": "latency", "phonetic": "/ˈleɪtənsi/", "pos": "n.", "meaning": "延迟；潜伏期", "meaning_en": "delay before a transfer of data begins", "sentence": "High latency turned his dramatic video-call speech into a comedy slideshow."},
            {"word": "encrypt", "phonetic": "/ɪnˈkrɪpt/", "pos": "v.", "meaning": "加密", "meaning_en": "to convert information into secret code", "sentence": "She decided to encrypt her secret noodle recipe so nobody could steal it."},
            {"word": "glitch", "phonetic": "/ɡlɪtʃ/", "pos": "n.", "meaning": "小故障；程序漏洞", "meaning_en": "a sudden minor malfunction in a system", "sentence": "A tiny glitch made the campus coffee machine dispense pure hot foam."},
            {"word": "simulate", "phonetic": "/ˈsɪmjuleɪt/", "pos": "v.", "meaning": "模拟；仿真", "meaning_en": "to imitate the conditions of a real process", "sentence": "Engineers simulate Mars dust storms before launching any rover."},
        ],
        "story": (
            "Last Friday, Kevin built a smart study {prototype} to {automate} his CET-6 review. "
            "He boasted that his {algorithm} was infinitely {scalable}, until a tiny {glitch} caused massive {latency} "
            "and started to {encrypt} his own homework into pirate slang. Now he can only {simulate} looking calm before class!"
        ),
    },
    "finance": {
        "topic": "Finance & Business",
        "keywords": ["finance", "business", "money", "stock", "economy", "economic", "market", "startup", "invest", "trade"],
        "words": [
            {"word": "dividend", "phonetic": "/ˈdɪvɪdend/", "pos": "n.", "meaning": "股息；红利", "meaning_en": "a share of profits paid to shareholders", "sentence": "Consistent study pays a bigger dividend than cramming the night before."},
            {"word": "inflation", "phonetic": "/ɪnˈfleɪʃn/", "pos": "n.", "meaning": "通货膨胀", "meaning_en": "a general rise in prices over time", "sentence": "Campus bubble-tea inflation is the real crisis students talk about."},
            {"word": "leverage", "phonetic": "/ˈliːvərɪdʒ/", "pos": "v./n.", "meaning": "充分利用；杠杆作用", "meaning_en": "to use something to maximum advantage", "sentence": "Smart founders leverage small wins to attract bigger partners."},
            {"word": "deficit", "phonetic": "/ˈdefɪsɪt/", "pos": "n.", "meaning": "赤字；不足额", "meaning_en": "the amount by which something falls short", "sentence": "After buying three keyboards, his wallet suffered a severe budget deficit."},
            {"word": "portfolio", "phonetic": "/pɔːtˈfəʊliəʊ/", "pos": "n.", "meaning": "投资组合；作品集", "meaning_en": "a collection of investments or creative works", "sentence": "Her portfolio includes both tech stocks and rare comic books."},
            {"word": "lucrative", "phonetic": "/ˈluːkrətɪv/", "pos": "adj.", "meaning": "利润丰厚的；赚钱的", "meaning_en": "producing a great deal of profit", "sentence": "Selling umbrellas outside the library on rainy days proved surprisingly lucrative."},
            {"word": "volatile", "phonetic": "/ˈvɒlətaɪl/", "pos": "adj.", "meaning": "波动剧烈的；不稳定的", "meaning_en": "liable to change rapidly and unpredictably", "sentence": "Cryptocurrency prices are more volatile than my mood on Monday morning."},
            {"word": "audit", "phonetic": "/ˈɔːdɪt/", "pos": "n./v.", "meaning": "审计；核查", "meaning_en": "an official inspection of accounts", "sentence": "Mom ran a surprise audit on my snack spending and froze my allowance."},
        ],
        "story": (
            "Mia tried to launch a {lucrative} dorm snack startup to fight milk-tea {inflation}. "
            "She hoped to {leverage} her roommate's {portfolio} of secret recipes, but the {volatile} late-night demand "
            "left a tragic cookie {deficit}. After a strict roommate {audit}, every investor still demanded a chocolate {dividend}!"
        ),
    },
    "movies-gaming": {
        "topic": "Movies & Gaming",
        "keywords": ["movie", "movies", "film", "game", "gaming", "anime", "music", "entertainment", "cinema", "drama"],
        "words": [
            {"word": "protagonist", "phonetic": "/prəˈtæɡənɪst/", "pos": "n.", "meaning": "主角；主人公", "meaning_en": "the leading character in a story or film", "sentence": "The protagonist never runs out of dramatic one-liners during a boss fight."},
            {"word": "cinematic", "phonetic": "/ˌsɪnəˈmætɪk/", "pos": "adj.", "meaning": "电影般的；极具画面感的", "meaning_en": "having qualities characteristic of motion pictures", "sentence": "The sunset over the stadium looked ridiculously cinematic."},
            {"word": "immersive", "phonetic": "/ɪˈmɜːsɪv/", "pos": "adj.", "meaning": "沉浸式的", "meaning_en": "seeming to surround the player or viewer completely", "sentence": "The VR headset was so immersive he tried to lean on a virtual table."},
            {"word": "sequel", "phonetic": "/ˈsiːkwəl/", "pos": "n.", "meaning": "续集；后续", "meaning_en": "a movie, book, or game that continues an earlier story", "sentence": "Fans waited seven years for the sequel and finished it in one weekend."},
            {"word": "spoiler", "phonetic": "/ˈspɔɪlər/", "pos": "n.", "meaning": "剧透", "meaning_en": "information that reveals a key plot twist in advance", "sentence": "Dropping a major spoiler in the group chat is an unforgivable crime."},
            {"word": "suspense", "phonetic": "/səˈspens/", "pos": "n.", "meaning": "悬念；紧张感", "meaning_en": "excited or anxious uncertainty about what may happen", "sentence": "The director stretched the suspense for ten silent minutes."},
            {"word": "strategy", "phonetic": "/ˈstrætədʒi/", "pos": "n.", "meaning": "策略；战略", "meaning_en": "a plan of action designed to achieve a goal", "sentence": "Our team's winning strategy was basically hiding until the final circle."},
            {"word": "encore", "phonetic": "/ˈɒŋkɔːr/", "pos": "n.", "meaning": "加演；安可", "meaning_en": "a repeated or additional performance demanded by fans", "sentence": "The crowd cheered so loudly that the band returned for a surprise encore."},
        ],
        "story": (
            "During movie night, Leo hyped up the {immersive} sci-fi {sequel} with {cinematic} sound effects. "
            "Right at the peak of {suspense}, his roommate accidentally yelled a giant {spoiler} about the {protagonist}! "
            "Leo's emergency {strategy} was throwing popcorn until everyone demanded a comedy {encore}."
        ),
    },
    "food-travel": {
        "topic": "Food & Travel",
        "keywords": ["food", "travel", "cook", "cooking", "cuisine", "restaurant", "trip", "vacation", "coffee", "tourism"],
        "words": [
            {"word": "itinerary", "phonetic": "/aɪˈtɪnərəri/", "pos": "n.", "meaning": "行程表；旅行计划", "meaning_en": "a planned route or journey schedule", "sentence": "Our 6 a.m. itinerary collapsed the moment we smelled fresh croissants."},
            {"word": "cuisine", "phonetic": "/kwɪˈziːn/", "pos": "n.", "meaning": "菜肴；风味美食", "meaning_en": "a style or method of cooking characteristic of a region", "sentence": "Exploring local street cuisine is the fastest way to understand a city."},
            {"word": "aromatic", "phonetic": "/ˌærəˈmætɪk/", "pos": "adj.", "meaning": "芳香的；香味浓郁的", "meaning_en": "having a pleasant and distinctive smell", "sentence": "The aromatic broth lured three hungry tourists straight into the alley."},
            {"word": "souvenir", "phonetic": "/ˌsuːvəˈnɪər/", "pos": "n.", "meaning": "纪念品", "meaning_en": "an item kept as a reminder of a place visited", "sentence": "His favorite souvenir was a fridge magnet shaped like a giant dumpling."},
            {"word": "authentic", "phonetic": "/ɔːˈθentɪk/", "pos": "adj.", "meaning": "正宗的；地道的", "meaning_en": "genuine and true to tradition", "sentence": "The chef insisted that authentic ramen needs twelve hours of simmering."},
            {"word": "excursion", "phonetic": "/ɪkˈskɜːʃn/", "pos": "n.", "meaning": "短途旅行；远足", "meaning_en": "a short journey or trip for pleasure", "sentence": "A quick island excursion turned into an unforgettable sunset picnic."},
            {"word": "savory", "phonetic": "/ˈseɪvəri/", "pos": "adj.", "meaning": "咸香的；开胃的", "meaning_en": "pleasantly salty or spicy rather than sweet", "sentence": "After hours of hiking, nothing beats a bowl of savory noodles."},
            {"word": "wander", "phonetic": "/ˈwɒndər/", "pos": "v.", "meaning": "漫步；闲逛", "meaning_en": "to walk around casually without a strict destination", "sentence": "We decided to ditch the map and wander through the night market."},
        ],
        "story": (
            "On our weekend {excursion}, we threw away the strict {itinerary} just to {wander} for {authentic} street {cuisine}. "
            "Following an {aromatic} trail of spices, we devoured {savory} pancakes and bought a glowing noodle {souvenir} "
            "that still guards our desk."
        ),
    },
    "health": {
        "topic": "Health & Medicine",
        "keywords": ["health", "medicine", "medical", "doctor", "sleep", "diet", "biology", "mental", "wellness"],
        "words": [
            {"word": "immunity", "phonetic": "/ɪˈmjuːnəti/", "pos": "n.", "meaning": "免疫力", "meaning_en": "the body's ability to resist infection", "sentence": "Seven hours of sleep boosts immunity far better than panic-drinking ginger tea."},
            {"word": "fatigue", "phonetic": "/fəˈtiːɡ/", "pos": "n.", "meaning": "疲劳；倦怠", "meaning_en": "extreme tiredness from mental or physical exertion", "sentence": "Midterm fatigue made him try to unlock his dorm door with a bus card."},
            {"word": "hydrate", "phonetic": "/ˈhaɪdreɪt/", "pos": "v.", "meaning": "补充水分", "meaning_en": "to absorb or supply water to the body", "sentence": "Remember to hydrate before your third iced Americano."},
            {"word": "chronic", "phonetic": "/ˈkrɒnɪk/", "pos": "adj.", "meaning": "慢性的；长期的", "meaning_en": "persisting for a long time or constantly recurring", "sentence": "Scrolling at 2 a.m. quickly becomes a chronic habit."},
            {"word": "remedy", "phonetic": "/ˈremədi/", "pos": "n.", "meaning": "疗法；补救办法", "meaning_en": "a treatment or solution for an illness or problem", "sentence": "Grandma's remedy for everything is hot water and a ten-minute nap."},
            {"word": "symptom", "phonetic": "/ˈsɪmptəm/", "pos": "n.", "meaning": "症状；征兆", "meaning_en": "a physical or mental sign of a condition", "sentence": "Yawning during a thrilling lecture is a classic symptom of late-night gaming."},
            {"word": "nutrient", "phonetic": "/ˈnjuːtriənt/", "pos": "n.", "meaning": "营养素；养分", "meaning_en": "a substance essential for growth and health", "sentence": "Instant noodles alone cannot supply every essential nutrient."},
            {"word": "vitality", "phonetic": "/vaɪˈtæləti/", "pos": "n.", "meaning": "活力；生命力", "meaning_en": "the state of being strong, active, and energetic", "sentence": "A brisk morning walk restored his vitality before the mock exam."},
        ],
        "story": (
            "Battling {chronic} exam-week {fatigue}, Sam mistook his alarm clock for a potato—definitely an alarming {symptom}! "
            "His doctor prescribed a simple {remedy}: {hydrate} properly, eat one real {nutrient} beyond chips, "
            "rebuild his {immunity}, and watch his {vitality} roar back."
        ),
    },
    "sports": {
        "topic": "Sports & Fitness",
        "keywords": ["sport", "sports", "fitness", "gym", "basketball", "football", "soccer", "running", "workout", "tennis"],
        "words": [
            {"word": "stamina", "phonetic": "/ˈstæmɪnə/", "pos": "n.", "meaning": "耐力；持久力", "meaning_en": "the ability to sustain prolonged physical or mental effort", "sentence": "A 125-minute CET-6 exam tests brain stamina just like a half-marathon."},
            {"word": "agility", "phonetic": "/əˈdʒɪləti/", "pos": "n.", "meaning": "敏捷；灵活性", "meaning_en": "the ability to move quickly and easily", "sentence": "With impressive agility, she dodged three puddles on her sprint to class."},
            {"word": "opponent", "phonetic": "/əˈpəʊnənt/", "pos": "n.", "meaning": "对手；竞争者", "meaning_en": "someone you compete against in a game or contest", "sentence": "Respecting a tough opponent makes victory twice as sweet."},
            {"word": "momentum", "phonetic": "/məʊˈmentəm/", "pos": "n.", "meaning": "势头；动量", "meaning_en": "the driving force gained by continuous progress", "sentence": "One three-pointer shifted the entire game's momentum."},
            {"word": "endurance", "phonetic": "/ɪnˈdjʊərəns/", "pos": "n.", "meaning": "忍耐力；耐力", "meaning_en": "capacity to withstand hardship or sustained exertion", "sentence": "Planking for two minutes feels like an ancient endurance test."},
            {"word": "tactics", "phonetic": "/ˈtæktɪks/", "pos": "n.", "meaning": "战术；策略", "meaning_en": "carefully planned actions to win a match", "sentence": "The coach drew brilliant tactics on a napkin during halftime."},
            {"word": "triumph", "phonetic": "/ˈtraɪʌmf/", "pos": "n./v.", "meaning": "胜利；大获成功", "meaning_en": "a great victory or achievement", "sentence": "Crossing the finish line felt like an unforgettable triumph."},
            {"word": "warmup", "phonetic": "/ˈwɔːmʌp/", "pos": "n.", "meaning": "热身运动", "meaning_en": "light exercise preparing the body for strenuous activity", "sentence": "Skipping the warmup is a fast way to walk like a penguin tomorrow."},
        ],
        "story": (
            "After skipping the {warmup}, Ben faced his fiercest ping-pong {opponent} armed with questionable {tactics}. "
            "His {agility} stunned the gym, but a five-minute rally tested his {stamina} and {endurance} to the limit. "
            "Riding pure crowd {momentum}, he smashed the winning shot for an epic {triumph}!"
        ),
    },
    "campus": {
        "topic": "Campus & Career",
        "keywords": ["campus", "career", "job", "interview", "university", "college", "study", "work", "internship", "exam"],
        "words": [
            {"word": "mentor", "phonetic": "/ˈmentɔːr/", "pos": "n.", "meaning": "导师；指导者", "meaning_en": "an experienced adviser who guides someone", "sentence": "A great mentor tells you both what you did right and what to fix next."},
            {"word": "deadline", "phonetic": "/ˈdedlaɪn/", "pos": "n.", "meaning": "截止日期", "meaning_en": "the latest time by which a task must be completed", "sentence": "Nothing unleashes superhuman typing speed like a midnight deadline."},
            {"word": "resume", "phonetic": "/ˈrezjuːmeɪ/", "pos": "n.", "meaning": "简历", "meaning_en": "a summary of education and work experience", "sentence": "She polished her resume until every bullet point showed real impact."},
            {"word": "collaborate", "phonetic": "/kəˈlæbəreɪt/", "pos": "v.", "meaning": "合作；协作", "meaning_en": "to work jointly on an activity or project", "sentence": "Students from three majors decided to collaborate on the hackathon."},
            {"word": "ambitious", "phonetic": "/æmˈbɪʃəs/", "pos": "adj.", "meaning": "有雄心的；有抱负的", "meaning_en": "having a strong desire to succeed or achieve", "sentence": "Setting an ambitious CET-6 target kept her focused all semester."},
            {"word": "competent", "phonetic": "/ˈkɒmpɪtənt/", "pos": "adj.", "meaning": "能干的；胜任的", "meaning_en": "having the necessary ability or skill to do something well", "sentence": "Calm preparation makes you feel competent in any interview."},
            {"word": "feedback", "phonetic": "/ˈfiːdbæk/", "pos": "n.", "meaning": "反馈；意见", "meaning_en": "helpful information given to improve performance", "sentence": "Honest feedback from peers saved our presentation slides."},
            {"word": "milestone", "phonetic": "/ˈmaɪlstəʊn/", "pos": "n.", "meaning": "里程碑；重要阶段", "meaning_en": "a significant stage or turning point in progress", "sentence": "Passing 550 on a mock exam was a huge milestone for the team."},
        ],
        "story": (
            "Facing an {ambitious} internship {deadline}, Maya asked her {mentor} for brutal {feedback} on her {resume}. "
            "She teamed up to {collaborate} on a mock interview until she felt totally {competent}—and celebrated her offer "
            "as the biggest {milestone} of senior year!"
        ),
    },
    "space-nature": {
        "topic": "Space & Nature",
        "keywords": ["space", "nature", "climate", "planet", "astronomy", "science", "ocean", "environment", "earth", "universe"],
        "words": [
            {"word": "gravity", "phonetic": "/ˈɡrævəti/", "pos": "n.", "meaning": "重力；引力", "meaning_en": "the natural force attracting objects toward a planet", "sentence": "In zero gravity, chasing a floating dumpling counts as cardio."},
            {"word": "eclipse", "phonetic": "/ɪˈklɪps/", "pos": "n.", "meaning": "日食；月食；黯然失色", "meaning_en": "an event where one celestial body obscures another", "sentence": "The whole campus rushed to the rooftop to watch the solar eclipse."},
            {"word": "ecosystem", "phonetic": "/ˈiːkəʊsɪstəm/", "pos": "n.", "meaning": "生态系统", "meaning_en": "a biological community of interacting organisms", "sentence": "Protecting wetlands keeps the entire coastal ecosystem thriving."},
            {"word": "orbit", "phonetic": "/ˈɔːbɪt/", "pos": "n./v.", "meaning": "轨道；环绕运行", "meaning_en": "the curved path of a celestial object or spacecraft", "sentence": "Thousands of satellites quietly orbit Earth every single hour."},
            {"word": "habitat", "phonetic": "/ˈhæbɪtæt/", "pos": "n.", "meaning": "栖息地；生活环境", "meaning_en": "the natural home of an animal or plant", "sentence": "The library corner is the natural habitat of finals-week students."},
            {"word": "glacier", "phonetic": "/ˈɡlæsiər/", "pos": "n.", "meaning": "冰川", "meaning_en": "a slowly moving mass of ice formed over centuries", "sentence": "Scientists measure each glacier to track global warming trends."},
            {"word": "phenomenon", "phonetic": "/fəˈnɒmɪnən/", "pos": "n.", "meaning": "现象；奇迹", "meaning_en": "a remarkable fact or event observed in nature", "sentence": "The northern lights are a breathtaking atmospheric phenomenon."},
            {"word": "sustain", "phonetic": "/səˈsteɪn/", "pos": "v.", "meaning": "维持；支撑", "meaning_en": "to keep something going continuously", "sentence": "Clean solar energy can sustain a research station for months."},
        ],
        "story": (
            "During a rare solar {eclipse}, astronauts in {orbit} tested how zero {gravity} affects a tiny plant {ecosystem}. "
            "Below on Earth, explorers camped beside a blue {glacier} to study how to {sustain} polar {habitat} life—calling the "
            "glowing sky an unforgettable {phenomenon}."
        ),
    },
}


def _match_curated_pack(topic: str) -> Dict[str, Any] | None:
    cleaned = topic.strip().lower()
    if not cleaned:
        return CURATED_PACKS["ai-tech"]
    if cleaned in CURATED_PACKS:
        return CURATED_PACKS[cleaned]
    for pack in CURATED_PACKS.values():
        if cleaned == pack["topic"].lower():
            return pack
        for kw in pack["keywords"]:
            if kw in cleaned or cleaned in kw:
                return pack
    return None


def _try_llm_pack(topic: str, count: int) -> Dict[str, Any] | None:
    api_key = os.getenv("MOONSHOT_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    base_url = (
        os.getenv("LLM_BASE_URL")
        or ("https://api.moonshot.cn/v1" if os.getenv("MOONSHOT_API_KEY") else "https://api.openai.com/v1")
    ).rstrip("/")
    model = os.getenv("LLM_MODEL") or ("kimi-k2.5" if os.getenv("MOONSHOT_API_KEY") else "gpt-4o-mini")

    prompt = (
        f"Generate {count} practical, common English words (single alphabetic words, length 5-12 letters, CET-6 useful) "
        f"related to the interest topic: '{topic}'. "
        "Also write a short, funny 2-3 sentence micro-story using 5-6 of those words wrapped in curly braces like {word}. "
        "Return ONLY valid JSON with keys: "
        '{"topic": "...", "words": [{"word": "...", "phonetic": "/.../", "pos": "n./v./adj.", '
        '"meaning": "concise Chinese meaning", "meaning_en": "short English definition", "sentence": "fun example sentence"}], '
        '"story": "..."}.'
    )
    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a witty English vocabulary coach. Output strict JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": 1100,
            },
            timeout=15.0,
        )
        if resp.status_code != 200:
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        match = re.search(r"\{[\s\S]*\}", content)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        words = parsed.get("words") or []
        valid_words: List[Dict[str, str]] = []
        seen = set()
        for item in words:
            w = re.sub(r"[^a-zA-Z]", "", str(item.get("word") or "")).lower()
            if len(w) < 4 or len(w) > 14 or w in seen:
                continue
            seen.add(w)
            valid_words.append(
                {
                    "word": w,
                    "phonetic": str(item.get("phonetic") or ""),
                    "pos": str(item.get("pos") or "n."),
                    "meaning": str(item.get("meaning") or item.get("meaning_en") or ""),
                    "meaning_en": str(item.get("meaning_en") or ""),
                    "sentence": str(item.get("sentence") or ""),
                }
            )
        if len(valid_words) < 4:
            return None
        return {
            "topic": str(parsed.get("topic") or topic.strip()),
            "source": "ai",
            "words": valid_words[:count],
            "story": str(parsed.get("story") or ""),
        }
    except Exception:
        return None


def generate_fun_word_pack(topic: str, count: int = 8) -> Dict[str, Any]:
    """Return a fun vocabulary pack + humorous micro-story for any user-specified interest area."""
    clean_topic = (topic or "").strip() or "AI & Tech"
    safe_count = max(5, min(10, int(count or 8)))

    matched = _match_curated_pack(clean_topic)
    if matched:
        return {
            "topic": matched["topic"],
            "source": "curated",
            "presets": FUN_TOPIC_PRESETS,
            "words": matched["words"][:safe_count],
            "story": matched["story"],
        }

    llm_pack = _try_llm_pack(clean_topic, safe_count)
    if llm_pack:
        return {
            **llm_pack,
            "presets": FUN_TOPIC_PRESETS,
        }

    # Instant offline fallback: blend high-utility CET-6 words tailored into a funny story for the custom topic
    fallback_words = [
        {"word": "curiosity", "phonetic": "/ˌkjʊəriˈɒsəti/", "pos": "n.", "meaning": "好奇心", "meaning_en": "a strong desire to know or learn", "sentence": f"Pure curiosity pulled everyone into exploring {clean_topic}."},
        {"word": "craft", "phonetic": "/krɑːft/", "pos": "n./v.", "meaning": "技艺；精心打造", "meaning_en": "skill in making or designing something", "sentence": f"Mastering the craft of {clean_topic} takes both humor and patience."},
        {"word": "spark", "phonetic": "/spɑːrk/", "pos": "v./n.", "meaning": "激发；火花", "meaning_en": "to trigger excitement or a bright idea", "sentence": f"One late-night chat about {clean_topic} can spark a wild project."},
        {"word": "quirky", "phonetic": "/ˈkwɜːrki/", "pos": "adj.", "meaning": "古怪有趣的；独特的", "meaning_en": "characterized by playful, unexpected traits", "sentence": f"Every {clean_topic} club has at least one quirky genius."},
        {"word": "mastery", "phonetic": "/ˈmɑːstəri/", "pos": "n.", "meaning": "精通；熟练掌握", "meaning_en": "comprehensive knowledge or skill in a subject", "sentence": f"Daily ten-minute sprints quietly build real mastery in {clean_topic}."},
        {"word": "breakthrough", "phonetic": "/ˈbreɪkθruː/", "pos": "n.", "meaning": "突破；重大进展", "meaning_en": "a sudden important discovery or success", "sentence": f"Her biggest {clean_topic} breakthrough happened right after a snack break."},
        {"word": "thrive", "phonetic": "/θraɪv/", "pos": "v.", "meaning": "茁壮成长；蓬勃发展", "meaning_en": "to grow or develop vigorously", "sentence": f"Great ideas about {clean_topic} thrive when friends swap tips."},
        {"word": "legend", "phonetic": "/ˈledʒənd/", "pos": "n.", "meaning": "传奇人物；传说", "meaning_en": "an extremely famous or admired person", "sentence": f"By finals week, he became a dorm legend in {clean_topic}."},
    ]
    story = (
        f"Driven by unstoppable {{curiosity}} about {clean_topic}, Alex joined a {{quirky}} campus club to sharpen his {{craft}}. "
        f"One funny accident managed to {{spark}} a surprise {{breakthrough}}, helping his {{mastery}} {{thrive}} "
        f"until everyone called him a true {{legend}}!"
    )
    return {
        "topic": clean_topic,
        "source": "curated_fallback",
        "presets": FUN_TOPIC_PRESETS,
        "words": fallback_words[:safe_count],
        "story": story,
    }
