```mermaid
flowchart LR
    subgraph P["ПРЕДИКТИВКА"]
        direction TB

        P0(["Периодически отбираем окна для анализа метрик"])
        P1[/"Метрики в окне"/]
        P2["Фильтруем пропуски в данных"]
        P3["Отправляем пачку на детекторы"]

        P0 --> P1 --> P2 --> P3

        subgraph DET["Детекторы"]
            direction LR

            subgraph D1["Стабильный"]
                direction TB
                S1["Спокойные значения: температура, уровень сигнала, пинг"]
                S2["Скользящее медианное + MAD"]
                S3["CUSUM"]
                S4["Резкие изменения"]
                S1 --> S2 --> S3 --> S4
            end

            subgraph D2["Количественный"]
                direction TB
                C1["Счётчики событий: перезагрузки, ошибки, переподключения"]
                C2["Скользящие квантили по частотам"]
                C3["События резко стали происходить чаще/реже"]
                C1 --> C2 --> C3
            end

            subgraph D3["Многомерный"]
                direction TB
                M1["Корреляции нескольких метрик"]
                M2["Расстояние Махаланобиса"]
                M3["Isolation Forest"]
                M4["Несколько резких изменений в одно время"]
                M1 --> M2 --> M3 --> M4
            end

            subgraph D4["Трендовый"]
                direction TB
                T1["Плавные значения: заряд, ёмкость батареи, флеш-память"]
                T2["Скользящая линейная регрессия для анализа наклона"]
                T3["Первая производная"]
                T4["Аномальный рост/падение"]
                T1 --> T2 --> T3 --> T4
            end

            subgraph D5["Сезонный"]
                direction TB
                W1["Регулярные значения: взаимодействия, нагрузка на CPU, трафик"]
                W2["Holt-Winters"]
                W3["Отклонение от регулярных значений"]
                W1 --> W2 --> W3
            end
        end

        P3 --> S1
        P3 --> C1
        P3 --> M1
        P3 --> T1
        P3 --> W1

        CLASS["Прогоняем описание метрик через классификатор"]
        SELECT["Отбираем подходящие детекторы для метрик"]

        S4 --> SELECT
        C3 --> SELECT
        M4 --> SELECT
        T4 --> SELECT
        W3 --> SELECT

        CLASS -->|"Классы метрик"| SELECT

        THRESHOLD["Отбрасываем по пороговым значениям и параметрам"]
        FILTER["Отбрасываем ложные через Decision API"]

        SELECT --> THRESHOLD --> FILTER
    end

    subgraph I["ИНЦИДЕНТЫ"]
        direction TB

        LOGS[/"Логи + краши"/]
        DEFMT{"Есть defmt template?"}

        REGEX["Вырезаем переменные регуляркой"]
        FINGERPRINT["Строим fingerprint из текстового лога, stacktrace, level"]
        USE_DEFMT["Используем defmt как fingerprint"]

        STACK["Добавляем stacktrace"]

        LOGS --> DEFMT
        DEFMT -->|"Нет"| REGEX
        REGEX --> FINGERPRINT
        DEFMT -->|"Да"| USE_DEFMT

        FINGERPRINT --> STACK
        USE_DEFMT --> STACK

        CONTEXT["Добавляем ближайшие логи и метрики"]
        SEVERITY["Оцениваем критичность через Decision API"]
        STATE["Добавляем состояние устройства: версии, билд"]

        STACK --> CONTEXT
        CONTEXT --> SEVERITY
        SEVERITY --> STATE

        SIMILAR{"Ищем похожие инциденты"}

        STATE --> SIMILAR

        EXISTING["Добавляем новое событие в старый инцидент"]
        NEW["Создаём новый инцидент с одним событием"]

        SIMILAR -->|"Есть"| EXISTING
        SIMILAR -->|"Нет"| NEW

        CARD["Отображаем в карточке инцидента общие данные и отдельные срабатывания"]

        NEW --> CARD

        AGENT["Запускаем агента с доступом к исходникам и данным инцидента"]

        CARD --> AGENT

        CAUSE["Причина"]
        REGRESSION["Регрессия: когда появилась"]
        FIX["Как исправить"]
        PR["Pull request"]

        AGENT --> CAUSE
        AGENT --> REGRESSION
        AGENT --> FIX
        FIX --> PR

        HUMAN["Получаем отклик от человека"]
        CARD --> HUMAN
        HUMAN -->|"Учитываем обратную связь"| SEVERITY
    end

    FILTER --> CONTEXT
    HUMAN -->|"Дополняем предыдущим контекстом"| FILTER

    style CARD fill:#b8efc5,stroke:#82bf91,color:#111

```