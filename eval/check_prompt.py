#!/usr/bin/env python3
"""
Автоматический линтер промптов для системных файлов проекта:
- видео:   ai_animation_prompt_system.md (v3.7+)
- статика: ai_static_generation_system.md (v1.0+)

Использование:
    pbpaste | python3 eval/check_prompt.py --mode loop
    pbpaste | python3 eval/check_prompt.py --target static --static-mode base
    pbpaste | python3 eval/check_prompt.py --target static --static-mode edit
    python3 eval/check_prompt.py --check-examples ai_animation_prompt_system.md
    python3 eval/check_prompt.py --check-examples ai_static_generation_system.md
"""

import argparse
import re
import sys
from pathlib import Path
from typing import List, Tuple

VIDEO_FORBIDDEN_WORDS = [
    (r"\bsmoothly\b", "Запрещённое слово `smoothly` (ведёт к перетеканию формы)"),
    (r"\bfluid\b", "Запрещённое слово `fluid` (ведёт к перетеканию формы)"),
    (r"\bgently\b", "Запрещённое слово `gently` (ведёт к мягкой деформации)"),
    (r"\borganic\b", "Запрещённое слово `organic` (ведёт к деформации)"),
    (r"\bmorph(?:s|ing|ed)?\b", "Запрещённое слово `morph`"),
    (r"\btransform(?:s|ing|ed)?\b", "Запрещённое слово `transform`"),
    (r"\bconcurrently\b", "Запрещённое слово `concurrently` (одновременность ломает корпус)"),
    (r"\bsimultaneously\b", "Запрещённое слово `simultaneously` (одновременность ломает корпус)"),
    (r"\bat the same time\b", "Запрещённая фраза `at the same time`"),
    (r"\belastic\b", "Запрещённое слово `elastic`"),
    (r"\bspringy?\b", "Запрещённое слово `spring/springy`"),
    (r"\bplayful\b", "Запрещённое слово `playful`"),
    (r"\bupdates?\b", "Запрещённое слово `update(s)` (риск перерисовки экрана/текста)"),
    (r"\brewrites?\b", "Запрещённое слово `rewrite(s)` (риск перерисовки текста)"),
    (r"\bcinematic\b", "Запрещённое слово `cinematic`"),
    (r"\bepic\b", "Запрещённое слово `epic`"),
    (r"\bbeautiful\b", "Запрещённое слово `beautiful`"),
    (r"\bglows brighter and brighter\b", "Запрещённая фраза `glows brighter and brighter`"),
    (r"\bflash(?:es|ing)?\b", "Запрещённое слово `flash/flashes` (мерцание)"),
    (r"\bflicker(?:s|ing)?\b", "Запрещённое слово `flicker` (мерцание)"),
    (r"\bloop(?:s|ing|ed)?\b", "Запрещённое слово `loop` (луп задаётся кадрами, а не текстом)"),
    (r"\bseamless(?:ly)?\b", "Запрещённое слово `seamless` (луп задаётся кадрами)"),
    (r"\bred background\b|\bblue background\b|\bgreen background\b|#ff0000|#0000ff",
     "Упоминание цвета/ключевого фона (заставляет модель менять фон)"),
    (r"\b\d+(?:\.\d+)?\s*(?:seconds?|secs?|fps|frames?)\b",
     "Упоминание секунд/кадров (длительность задаётся в настройках)"),
]

VIDEO_WARNING_WORDS = [
    (r"\bwhile\b", "Осторожно: слово `while` — проверьте, что оно не задаёт два одновременных движения"),
    (r"\bgear(?:s)?\b", "Осторожно: слово `gear` — допустимо только если на кадре явно видны зубья"),
    (r"\b(?:to the )?(?:left|right(?!\s+after\b))\b",
     "Осторожно: `left/right` — в изометрии лучше задавать направление через детали объекта"),
    (r"\b(?:a tiny bit|(?<!brightens )slightly(?!\s+brighter))\b",
     "Осторожно: `slightly / a tiny bit` — допустимо для яркости света, но НЕ для хода детали"),
]

STATIC_FORBIDDEN_WORDS = [
    (r"#ff0000|\bred background\b|\bchroma\s*key\b",
     "Нельзя генерировать базовую статику на красном ключевом фоне (#FF0000 даёт красные рефлексы)"),
    (r"\bintricate micro-details\b|\bhyper-detailed\b|\bgreebles?\b|\bcomplex wiring\b",
     "Запрещённый микрошум (`micro-details / hyper-detailed / greebles / complex wiring`) — мерцает в анимации"),
    (r"\bneon glow\b|\bbright bloom\b|\blens flare\b|\bvolumetric fog\b",
     "Запрещённые спецэффекты (`neon glow / bright bloom / lens flare / volumetric fog`)"),
    (r"\bchrome mirror\b|\bheavy glass refraction\b|\bcaustics\b",
     "Нестабильные для анимации материалы (`chrome mirror / heavy glass refraction / caustics`)"),
    (r"\bcolored rim light\b|\bcinematic shadows\b|\bdramatic purple\b",
     "Цветные контровики и драматичные тени мешают вырезанию и возврату статики"),
    (r"\binfographic\b|\bdashboard with numbers\b|\bui typography\b|\bholographic dashboard\b",
     "Вшитая инфографика/текст на объекте (накладывается только в After Effects)"),
    (r"\bclose-up\b|\bwide-angle distortion\b",
     "Обрезающий крупный план или широкоугольные искажения (`close-up / wide-angle distortion`)"),
    (r"\b8k\b|\boctane render\b|\btrending on artstation\b",
     "Мусорные рендер-теги (`8k / octane render / trending on artstation`)"),
]


def check_common_format(stripped: str) -> List[str]:
    errors: List[str] = []
    if re.search(r"[А-Яа-яЁё]", stripped):
        errors.append("Найдена кириллица (в режиме «Промпт» должен быть только английский текст).")
    if stripped.startswith(("```", "#", ">", '"', "'")) or "PROMPT:" in stripped:
        errors.append("Лишнее форматирование (кавычки, markdown-блок или заголовок PROMPT:).")
    if re.search(r"negative\s+prompt", stripped, re.IGNORECASE):
        errors.append("В промпт попал блок Negative prompt.")
    return errors


def lint_video_prompt(
    text: str,
    mode: str = "loop",
    model: str = "kling",
    camera_moves: bool = False,
) -> Tuple[List[str], List[str]]:
    stripped = text.strip()
    if not stripped:
        return ["Промпт пустой."], []

    errors = check_common_format(stripped)
    warnings: List[str] = []

    words = re.findall(r"[A-Za-z0-9'-]+", stripped)
    word_count = len(words)
    if model == "runway":
        if word_count > 60:
            errors.append(f"Для Runway промпт слишком длинный: {word_count} слов (лимит 60).")
    else:
        if word_count < 45:
            warnings.append(f"Промпт коротковат: {word_count} слов (ориентир 70–130).")
        elif word_count > 140:
            warnings.append(f"Промпт длинноват: {word_count} слов (ориентир 70–130).")

    for pattern, msg in VIDEO_FORBIDDEN_WORDS:
        if re.search(pattern, stripped, re.IGNORECASE):
            errors.append(msg)

    for pattern, msg in VIDEO_WARNING_WORDS:
        if re.search(pattern, stripped, re.IGNORECASE):
            warnings.append(msg)

    has_hold = bool(
        re.search(
            r"hold the final state|stays there until the end|nothing else moves until the end",
            stripped,
            re.IGNORECASE,
        )
    )
    if mode == "loop":
        if has_hold:
            errors.append("В режиме `loop` запрещены фразы `Hold the final state` / `nothing else moves until the end`.")
    elif mode == "linear":
        if not camera_moves and not has_hold:
            errors.append(
                "В режиме `linear` отсутствует фраза финального покоя (`Hold the final state` / `nothing else moves until the end`)."
            )
    elif mode == "transition":
        if not re.search(r"final frame|end frame", stripped, re.IGNORECASE):
            warnings.append("В режиме `transition` обычно ссылаются на конечный кадр (`to the position shown in the final frame`).")

    has_static_cam = bool(re.search(r"static locked camera", stripped, re.IGNORECASE))
    if camera_moves:
        if has_static_cam:
            errors.append("Для сценария с движением камеры указано `Static locked camera`.")
    else:
        if not has_static_cam:
            errors.append("Отсутствует закрепление камеры `Static locked camera`.")

    if model == "veo":
        if not re.search(r"no sound,\s*no music", stripped, re.IGNORECASE):
            warnings.append("Для модели Veo рекомендуется добавлять `No sound, no music.` в конце.")

    return errors, warnings


def lint_static_prompt(
    text: str,
    static_mode: str = "base",
) -> Tuple[List[str], List[str]]:
    stripped = text.strip()
    if not stripped:
        return ["Промпт пустой."], []

    errors = check_common_format(stripped)
    warnings: List[str] = []

    words = re.findall(r"[A-Za-z0-9'-]+", stripped)
    word_count = len(words)

    for pattern, msg in STATIC_FORBIDDEN_WORDS:
        if re.search(pattern, stripped, re.IGNORECASE):
            errors.append(msg)

    if static_mode == "base":
        if word_count < 60:
            warnings.append(f"Промпт базовой статики коротковат: {word_count} слов (ориентир 80–150).")
        elif word_count > 175:
            warnings.append(f"Промпт базовой статики длинноват: {word_count} слов (ориентир 80–150).")

        if not re.search(r"margin|fully inside|nothing cropped", stripped, re.IGNORECASE):
            errors.append("Не зафиксирован запас по краям и целостность кадра (`margin / fully inside / nothing cropped`).")
        if not re.search(r"uniform|flat|solid background|isolated", stripped, re.IGNORECASE):
            errors.append("Не зафиксирован ровный однотонный нейтральный фон (`flat uniform ... background`).")
        if not re.search(r"(?:no|free of|zero|without)\s+(?:[a-z,\s]+?\s+)?(?:text|typography|logos?)", stripped, re.IGNORECASE):
            errors.append("Не зафиксирован запрет текста и логотипов на объекте (`no text, no logos`).")
    elif static_mode == "edit":
        if not re.search(r"exact same.*?(?:camera|framing|silhouette)", stripped, re.IGNORECASE):
            errors.append("В промпте второго кадра (`edit`) отсутствует жёсткий якорь сохранения ракурса и кадра (`Keep the exact same ... camera angle, framing`).")

    return errors, warnings


def check_system_file_examples(path: Path) -> int:
    """Автоматически проверяет все положительные примеры в системном файле (видео или статики)."""
    content = path.read_text(encoding="utf-8")
    is_static = "ai_static_generation_system" in path.name or "## 9. Примеры" in content

    if is_static:
        sec = re.search(r"## 9\. Примеры(.+?)(?=\n## 10\.)", content, re.DOTALL)
    else:
        sec = re.search(r"## 13\. Примеры(.+?)(?=\n## 14\.)", content, re.DOTALL)

    if not sec:
        print(f"Не найден раздел с примерами в {path}.", file=sys.stderr)
        return 1

    block = sec.group(1).split("**Так писать нельзя.**")[0]
    entries = re.findall(r"\*\*(.+?)\*\*(.+?)\n\n>\s*(.+?)(?=\n\n|\Z)", block, re.DOTALL)
    if not entries:
        print(f"Не найдено ни одного примера в {path}.", file=sys.stderr)
        return 1

    total_errors = 0
    for title, meta, prompt in entries:
        title_clean = title.strip()
        meta_lower = (title + " " + meta).lower()
        words = len(re.findall(r"[A-Za-z0-9'-]+", prompt))

        if is_static:
            smode = "edit" if any(k in meta_lower for k in ("со светом", "конечный кадр", "в разрезе")) else "base"
            errors, warnings = lint_static_prompt(prompt.strip(), static_mode=smode)
            tag = f"target=static, static_mode={smode}"
        else:
            if "есть конечный кадр" in meta_lower or "переход" in meta_lower:
                mode = "transition"
            elif "линейная" in meta_lower:
                mode = "linear"
            else:
                mode = "loop"
            camera_moves = "вращение" in meta_lower and "камер" in meta_lower
            errors, warnings = lint_video_prompt(prompt.strip(), mode=mode, camera_moves=camera_moves)
            tag = f"target=video, mode={mode}, cam_moves={camera_moves}"

        status = "OK" if not errors else "FAIL"
        print(f"[{status}] {title_clean} ({tag}, {words} слов)")
        for e in errors:
            print(f"   ERROR: {e}")
            total_errors += 1
        for w in warnings:
            print(f"   WARN:  {w}")

    return 1 if total_errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Линтер промптов для системных файлов видео и статики")
    parser.add_argument("--target", choices=["video", "static"], default="video",
                        help="Какой промпт проверяем: video (по умолчанию) или static")
    parser.add_argument("--mode", choices=["loop", "linear", "transition"], default="loop",
                        help="Для --target video: режим подключения кадров (по умолчанию: loop)")
    parser.add_argument("--static-mode", choices=["base", "edit"], default="base",
                        help="Для --target static: base (базовая статика) или edit (со светом / конечный кадр / в разрезе)")
    parser.add_argument("--model", choices=["kling", "veo", "seedance", "runway", "other"], default="kling",
                        help="Для --target video: целевая видеомодель (по умолчанию: kling)")
    parser.add_argument("--camera-moves", action="store_true",
                        help="Для --target video: разрешить движение камеры (сценарий «Вращение»)")
    parser.add_argument("--file", type=Path, help="Путь к файлу с промптом (иначе читает stdin)")
    parser.add_argument("--check-examples", type=Path,
                        help="Проверить все положительные примеры в указанном системном файле")
    args = parser.parse_args()

    if args.check_examples:
        return check_system_file_examples(args.check_examples)

    text = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
    words = len(re.findall(r"[A-Za-z0-9'-]+", text))

    if args.target == "static":
        errors, warnings = lint_static_prompt(text, static_mode=args.static_mode)
        summary = f"target=static, static_mode={args.static_mode}, {words} слов"
    else:
        errors, warnings = lint_video_prompt(text, mode=args.mode, model=args.model, camera_moves=args.camera_moves)
        summary = f"target=video, mode={args.mode}, model={args.model}, {words} слов"

    if not errors:
        print(f"[OK] Промпт прошёл автоматическую проверку ({summary}).")
    else:
        print(f"[FAIL] Найдено ошибок: {len(errors)} ({summary}).")
        for e in errors:
            print(f"  ERROR: {e}")
    for w in warnings:
        print(f"  WARN:  {w}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
