# Политика конфиденциальности и удаление данных — «Неделька»

Публичные страницы для консолей App Store, Google Play и RuStore.

- Политика: https://draco74-glitch.github.io/nedelya-policy/
- Удаление данных: https://draco74-glitch.github.io/nedelya-policy/data-deletion.html

## Как это устроено

Единственный источник правды — `store/privacy/*.md`. Workflow
`policy-pages.yml` проверяет их (`tools/build_policy_site.py --check`)
и собирает статический HTML на GitHub Pages. Страница без JS и без
внешних запросов: приложение не собирает данные пользователя, и
страница — тоже.

Ворота fail-closed: незаполненные поля оператора «【…】» рушат
публикацию до деплоя, поэтому текст с заглушкой не может ни
опубликоваться, ни пройти модерацию сторов.

## Изменить текст

Правьте только `store/privacy/policy_ru.md` или
`store/privacy/data_deletion_ru.md` и коммитьте в `main` — страница
пересоберётся автоматически.

Локальная проверка перед коммитом:

```bash
python3 tools/build_policy_site.py --check
python3 tools/build_policy_site.py --output site
```

Исходный код приложения находится в закрытом репозитории; здесь только
те документы о приватности, которые по правилам сторов обязаны быть
публичными.
