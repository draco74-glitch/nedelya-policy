#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ворота и сборка privacy-страницы «Недельки» (S13.31, остаток P0-4).

Консоли трёх сторов требуют публичный URL политики конфиденциальности
и инструкции удаления данных. Серверной части у релиза нет (решение
владельца от 20.12.2026), поэтому страница публикуется как статический
сайт на GitHub Pages — workflow .github/workflows/policy-pages.yml.

Единственный источник правды — store/privacy/policy_ru.md и
store/privacy/data_deletion_ru.md (те же файлы, что проверяет
tools/store_lint.py). Этот скрипт:

- валидирует документы ДО публикации (fail-closed): незаполненные
  поля «【…】», редакционные заметки «Размещение: …», отсутствие
  обязательных разделов и контактов рушат публикацию — страница с
  заглушками не доезжает до хостинга и не попадает в консоли сторов;
- конвертирует Markdown в два HTML без JS и без внешних запросов
  (стили инлайн, системные шрифты): «сбора нет» — принцип и самой
  страницы политики, никаких сторонних ресурсов она не грузит;
- проверяет результат сборки (файлы не пустые, каркас валиден,
  заглушек нет).

Запуск:
    python3 tools/build_policy_site.py --check        # только ворота
    python3 tools/build_policy_site.py --output site  # ворота + сборка
Выход: 0 — публикация открыта, 1 — закрыта (со списком причин).
Инструкция оператора: docs/process/policy_pages.md.
"""
import argparse
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIVACY = os.path.join(ROOT, "store", "privacy")

# (источник Markdown, имя HTML-страницы, другая страница, ссылка на неё)
PAGES = [
    ("policy_ru.md", "index.html", "data-deletion.html", "Удаление данных"),
    ("data_deletion_ru.md", "data-deletion.html", "index.html",
     "Политика конфиденциальности"),
]

# Обязательное содержание (инварианты публикации; тот же факт, что
# проверяет store_lint.py — осознанное дублирование: страница
# публикуется независимо от остальных метаданных сторов).
REQUIRED_TOKENS = {
    "policy_ru.md": [
        ("152-ФЗ", "ссылка на закон"),
        ("dracoilv@yandex.ru", "контакт для обращений"),
        ("data_deletion_ru.md", "ссылка на инструкцию удаления"),
    ],
    "data_deletion_ru.md": [
        ("Удалите приложение", "шаг удаления деинсталляцией"),
        ("dracoilv@yandex.ru", "контакт для обращений"),
    ],
}

CSS = """
:root { color-scheme: light dark; }
body { margin: 0; font-family: -apple-system, "Segoe UI", Roboto,
  "PT Sans", "Noto Sans", Arial, sans-serif; line-height: 1.62;
  background: #fbfbfa; color: #20262b; }
main { max-width: 46rem; margin: 0 auto; padding: 1.1rem 1.25rem 3rem; }
header.site { display: flex; justify-content: space-between;
  align-items: baseline; gap: .6rem; font-size: .95rem;
  border-bottom: 1px solid rgba(127,127,127,.28);
  padding-bottom: .6rem; margin-bottom: 1.5rem; }
.brand { font-weight: 600; letter-spacing: .01em; }
h1 { font-size: 1.5rem; line-height: 1.28; margin: 0 0 .7rem; }
h2 { font-size: 1.16rem; margin: 1.75rem 0 .4rem; }
h3 { font-size: 1.02rem; margin: 1.3rem 0 .3rem; }
p { margin: .65rem 0; }
ul, ol { padding-left: 1.35rem; margin: .6rem 0; }
li { margin: .3rem 0; }
a { color: #1a63d8; }
strong { font-weight: 600; }
hr { border: 0; border-top: 1px solid rgba(127,127,127,.35);
  margin: 1.4rem 0; }
@media (prefers-color-scheme: dark) {
  body { background: #16191d; color: #e6e9ec; }
  a { color: #8ab4ff; }
  hr { border-top-color: rgba(127,127,127,.4); }
}
"""


def inline_html(text):
    """Инлайн-разметка: экранирование → ссылки → **жирный** → *курсив* →
    перелинковка документов → адреса почты."""
    s = html.escape(text, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    # Внутри страницы имя файла инструкции — ссылка на вторую страницу.
    s = s.replace("data_deletion_ru.md",
                  '<a href="data-deletion.html">data_deletion_ru.md</a>')
    s = re.sub(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
               r'<a href="mailto:\1">\1</a>', s)
    return s


def markdown_to_html(md):
    """Подмножество Markdown источников: #/##/###, ---, «- » и «N. »
    списки (с продолжениями строк отступом), абзацы, инлайн-разметка."""
    out = []
    para = []
    mode = None    # None | "ul" | "ol"
    items = []

    def close_list():
        nonlocal mode, items
        if mode:
            tag = "ul" if mode == "ul" else "ol"
            body = "".join(f"<li>{inline_html(it)}</li>" for it in items)
            out.append(f"<{tag}>{body}</{tag}>")
            mode, items = None, []

    def close_para():
        nonlocal para
        if para:
            out.append(f"<p>{inline_html(' '.join(para))}</p>")
            para = []

    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            close_para()
            close_list()
            continue
        if line.startswith("### "):
            close_para(); close_list()
            out.append(f"<h3>{inline_html(line[4:])}</h3>")
        elif line.startswith("## "):
            close_para(); close_list()
            out.append(f"<h2>{inline_html(line[3:])}</h2>")
        elif line.startswith("# "):
            close_para(); close_list()
            out.append(f"<h1>{inline_html(line[2:])}</h1>")
        elif line.strip() == "---":
            close_para(); close_list()
            out.append("<hr>")
        elif re.match(r"^\s*- ", raw):
            close_para()
            if mode != "ul":
                close_list()
                mode, items = "ul", []
            items.append(re.match(r"^\s*- (.*)$", raw).group(1).strip())
        elif re.match(r"^\s*\d+\. ", raw):
            close_para()
            if mode != "ol":
                close_list()
                mode, items = "ol", []
            items.append(re.match(r"^\s*\d+\. (.*)$", raw).group(1).strip())
        elif mode and (raw.startswith("  ") or raw.startswith("\t")):
            items[-1] += " " + line.strip()
        else:
            close_list()
            para.append(line.strip())
    close_para()
    close_list()
    return "\n".join(out)


def validate():
    """Ворота публикации. Возвращает (ошибки, {источник: markdown})."""
    errors = []
    docs = {}
    for source, page, _, _ in PAGES:
        path = os.path.join(PRIVACY, source)
        if not os.path.exists(path):
            errors.append(f"нет файла store/privacy/{source}")
            continue
        md = open(path, encoding="utf-8").read()
        docs[source] = md
        if not md.strip():
            errors.append(f"{source}: файл пустой")
            continue

        # Заглушки полей оператора — публикация закрыта (fail-closed).
        for n, line in enumerate(md.splitlines(), 1):
            if "【" in line or "】" in line:
                errors.append(
                    f"{source}:{n}: незаполненное поле 【…】 — заполните "
                    "перед публикацией (docs/process/policy_pages.md, "
                    "раздел «Поля оператора»)")

        # Редакционные заметки не публикуются: место им — в runbook.
        for n, line in enumerate(md.splitlines(), 1):
            if re.match(r"^\s*\*?Размещение:", line):
                errors.append(
                    f"{source}:{n}: редакционная заметка «Размещение: …» "
                    "не должна попадать на страницу — перенесите её в "
                    "docs/process/policy_pages.md")

        # Структура: один H1, минимум два H2.
        h1 = re.findall(r"^# (.+)$", md, re.M)
        if len(h1) != 1:
            errors.append(f"{source}: заголовков H1 должно быть 1, "
                           f"найдено {len(h1)}")
        elif "Неделька" not in h1[0]:
            errors.append(f"{source}: в H1 нет названия приложения")
        h2 = re.findall(r"^## (.+)$", md, re.M)
        if len(h2) < 2:
            errors.append(f"{source}: разделов H2 меньше двух ({len(h2)})")

        # Обязательное содержание.
        for token, why in REQUIRED_TOKENS[source]:
            if token.lower() not in md.lower():
                errors.append(f"{source}: нет {why} («{token}»)")
    return errors, docs


def build_page(md, other_href, other_label):
    title = re.search(r"^# (.+)$", md, re.M).group(1)
    body = markdown_to_html(md)
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="description" content="{html.escape(title, quote=True)} — мобильное приложение «Неделька». Все данные хранятся только на устройстве пользователя.">
<title>{html.escape(title, quote=True)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
<header class="site">
<span class="brand">Неделька</span>
<a href="{other_href}">{other_label} →</a>
</header>
{body}
</main>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Ворота и сборка privacy-страницы «Недельки» "
                    "(публикация — GitHub Pages, workflow policy-pages)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true",
                      help="только валидация (ворота публикации)")
    mode.add_argument("--output", metavar="DIR",
                      help="собрать статический сайт в каталог DIR")
    args = parser.parse_args()

    errors, docs = validate()
    if errors:
        print("ПУБЛИКАЦИЯ POLICY ЗАКРЫТА — "
              f"{len(errors)} блокер(ов):")
        for e in errors:
            print("  -", e)
        print("\nПоля оператора и дату публикации заполните в "
              "store/privacy/policy_ru.md (инструкция — "
              "docs/process/policy_pages.md); после коммита страница "
              "публикуется workflow policy-pages автоматически.")
        sys.exit(1)

    if args.check:
        print("OK: ворота публикации зелёные — policy_ru.md и "
              "data_deletion_ru.md заполнены и готовы к размещению.")
        sys.exit(0)

    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for source, page, other, other_label in PAGES:
        html_text = build_page(docs[source], other, other_label)
        path = os.path.join(out_dir, page)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_text)
        written.append((page, len(html_text.encode("utf-8"))))

    # Контроль результата: не пустой, каркас на месте, заглушек нет.
    for page, _ in written:
        path = os.path.join(out_dir, page)
        content = open(path, encoding="utf-8").read()
        if "</html>" not in content or 'lang="ru"' not in content:
            print(f"ОШИБКА СБОРКИ: {page} — каркас HTML неполный")
            sys.exit(1)
        if "【" in content:
            print(f"ОШИБКА СБОРКИ: {page} — в страницу попала заглушка 【…】")
            sys.exit(1)

    print("OK: privacy-страница собрана (без JS и внешних запросов):")
    for page, size in written:
        print(f"  - {page} — {size} байт")
    print("\nДеплой — workflow policy-pages (GitHub Pages). URL политики "
          "и удаления — в консоли сторов; куда именно — "
          "docs/process/policy_pages.md, раздел «URL в консолях».")


if __name__ == "__main__":
    main()
