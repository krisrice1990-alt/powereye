/*
 * Eyedro dashboard card.
 *
 * One card, three designs the user picks in the card editor:
 *   highlights - like the MyEyedro Highlights page: live power,
 *                hourly bars for today, today's total + projection,
 *                max/min demand, cost/rate when a rate is set.
 *   simple     - a clean list of every reading.
 *   big        - large number tiles.
 *
 * Vanilla JS custom element, no build step, no external requests.
 * Entities are auto-detected from this integration's naming; explicit
 * overrides in the card config cover multi-device homes.
 */
"use strict";

/* ------------------------------------------------------------------ */
/* Pure helpers (unit-tested in tests/card.test.js)                    */
/* ------------------------------------------------------------------ */

const AGGREGATE_KEYS = [
  "total_power",
  "total_current",
  "average_voltage",
  "average_power_factor",
  "energy_imported",
  "energy_exported",
  "total_energy",
];

/* User-facing strings, keyed off hass.language (fallback English). */
const STRINGS = {
  "en": {
    "unavailable": "Unavailable",
    "design_highlights": "Highlights — graph, today, demand",
    "design_simple": "Simple — list of readings",
    "design_big": "Big numbers — large tiles",
    "design": "Design",
    "title_optional": "Title (optional)",
    "rate_label": "Electricity rate per kWh (optional)",
    "currency": "Currency symbol",
    "entity_prefix": "Which Eyedro — entity prefix (optional)",
    "total_power_entity": "Total power entity (optional override)",
    "energy_imported_entity": "Energy imported entity (optional override)",
    "rate_helper": "Leave empty to hide the cost tiles. The card never invents a price.",
    "prefix_helper": "Only needed with more than one Eyedro. Example: sensor.solar_",
    "total_power": "Total power",
    "total_current": "Total current",
    "avg_voltage": "Average voltage",
    "avg_pf": "Average power factor",
    "energy_imported": "Energy imported",
    "energy_exported": "Energy exported",
    "total_energy": "Total energy",
    "sensor": "Sensor {n}",
    "power": "Power",
    "voltage": "Voltage",
    "current": "Current",
    "power_factor": "Power factor",
    "now": "now",
    "today_by_hour": "Today by hour (kWh)",
    "graph_unavailable": "Today's graph needs Home Assistant history, which is not available right now. Live readings above still work.",
    "graph_collecting": "Collecting today's graph — it fills in as the day goes on.",
    "todays_total": "Today's total",
    "projected_today": "Projected today {v}",
    "max_demand": "Maximum demand",
    "min_demand": "Minimum demand",
    "today": "today",
    "cost_today": "Cost today",
    "projected": "Projected {v}",
    "current_rate": "Current rate",
    "highlights": "Highlights",
    "no_entities": "No Eyedro readings found yet. Add the Eyedro integration first, or pick the entities in this card's editor if your Eyedro has a different name.",
    "axis": [
      "12am",
      "6am",
      "12pm",
      "6pm",
      "12am"
    ],
    "description": "Eyedro energy monitor with a choice of designs: Highlights, Simple, or Big numbers."
  },
  "es": {
    "unavailable": "No disponible",
    "design_highlights": "Destacados — gráfico, hoy, demanda",
    "design_simple": "Simple — lista de lecturas",
    "design_big": "Números grandes — mosaicos grandes",
    "design": "Diseño",
    "title_optional": "Título (opcional)",
    "rate_label": "Tarifa eléctrica por kWh (opcional)",
    "currency": "Símbolo de moneda",
    "entity_prefix": "Qué Eyedro — prefijo de entidad (opcional)",
    "total_power_entity": "Entidad de potencia total (anulación opcional)",
    "energy_imported_entity": "Entidad de energía importada (anulación opcional)",
    "rate_helper": "Déjalo vacío para ocultar los mosaicos de coste. La tarjeta nunca inventa un precio.",
    "prefix_helper": "Solo necesario con más de un Eyedro. Ejemplo: sensor.solar_",
    "total_power": "Potencia total",
    "total_current": "Corriente total",
    "avg_voltage": "Voltaje medio",
    "avg_pf": "Factor de potencia medio",
    "energy_imported": "Energía importada",
    "energy_exported": "Energía exportada",
    "total_energy": "Energía total",
    "sensor": "Sensor {n}",
    "power": "Potencia",
    "voltage": "Voltaje",
    "current": "Corriente",
    "power_factor": "Factor de potencia",
    "now": "ahora",
    "today_by_hour": "Hoy por hora (kWh)",
    "graph_unavailable": "El gráfico de hoy necesita el historial de Home Assistant, que no está disponible ahora. Las lecturas en vivo de arriba siguen funcionando.",
    "graph_collecting": "Recopilando el gráfico de hoy: se completa a medida que avanza el día.",
    "todays_total": "Total de hoy",
    "projected_today": "Proyección de hoy {v}",
    "max_demand": "Demanda máxima",
    "min_demand": "Demanda mínima",
    "today": "hoy",
    "cost_today": "Coste de hoy",
    "projected": "Proyección {v}",
    "current_rate": "Tarifa actual",
    "highlights": "Destacados",
    "no_entities": "Aún no se encontraron lecturas de Eyedro. Añade primero la integración Eyedro, o elige las entidades en el editor de esta tarjeta si tu Eyedro tiene otro nombre.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Monitor de energía Eyedro con diseños a elegir: Destacados, Simple o Números grandes."
  },
  "fr": {
    "unavailable": "Indisponible",
    "design_highlights": "Points forts — graphique, aujourd'hui, demande",
    "design_simple": "Simple — liste des mesures",
    "design_big": "Grands chiffres — grandes tuiles",
    "design": "Design",
    "title_optional": "Titre (optionnel)",
    "rate_label": "Tarif d'électricité par kWh (optionnel)",
    "currency": "Symbole monétaire",
    "entity_prefix": "Quel Eyedro — préfixe d'entité (optionnel)",
    "total_power_entity": "Entité puissance totale (remplacement optionnel)",
    "energy_imported_entity": "Entité énergie importée (remplacement optionnel)",
    "rate_helper": "Laissez vide pour masquer les tuiles de coût. La carte n'invente jamais de prix.",
    "prefix_helper": "Uniquement nécessaire avec plusieurs Eyedro. Exemple : sensor.solar_",
    "total_power": "Puissance totale",
    "total_current": "Courant total",
    "avg_voltage": "Tension moyenne",
    "avg_pf": "Facteur de puissance moyen",
    "energy_imported": "Énergie importée",
    "energy_exported": "Énergie exportée",
    "total_energy": "Énergie totale",
    "sensor": "Capteur {n}",
    "power": "Puissance",
    "voltage": "Tension",
    "current": "Courant",
    "power_factor": "Facteur de puissance",
    "now": "maintenant",
    "today_by_hour": "Aujourd'hui par heure (kWh)",
    "graph_unavailable": "Le graphique du jour nécessite l'historique de Home Assistant, indisponible pour le moment. Les mesures en direct ci-dessus fonctionnent toujours.",
    "graph_collecting": "Collecte du graphique du jour — il se remplit au fil de la journée.",
    "todays_total": "Total du jour",
    "projected_today": "Projection du jour {v}",
    "max_demand": "Demande maximale",
    "min_demand": "Demande minimale",
    "today": "aujourd'hui",
    "cost_today": "Coût du jour",
    "projected": "Projection {v}",
    "current_rate": "Tarif actuel",
    "highlights": "Points forts",
    "no_entities": "Aucune mesure Eyedro trouvée pour le moment. Ajoutez d'abord l'intégration Eyedro, ou choisissez les entités dans l'éditeur de cette carte si votre Eyedro porte un autre nom.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Moniteur d'énergie Eyedro avec choix de designs : Points forts, Simple ou Grands chiffres."
  },
  "de": {
    "unavailable": "Nicht verfügbar",
    "design_highlights": "Highlights — Diagramm, heute, Bedarf",
    "design_simple": "Einfach — Liste der Messwerte",
    "design_big": "Große Zahlen — große Kacheln",
    "design": "Design",
    "title_optional": "Titel (optional)",
    "rate_label": "Strompreis pro kWh (optional)",
    "currency": "Währungssymbol",
    "entity_prefix": "Welcher Eyedro — Entitätenpräfix (optional)",
    "total_power_entity": "Entität Gesamtleistung (optionale Überschreibung)",
    "energy_imported_entity": "Entität importierte Energie (optionale Überschreibung)",
    "rate_helper": "Leer lassen, um die Kostenkacheln auszublenden. Die Karte erfindet nie einen Preis.",
    "prefix_helper": "Nur bei mehr als einem Eyedro nötig. Beispiel: sensor.solar_",
    "total_power": "Gesamtleistung",
    "total_current": "Gesamtstrom",
    "avg_voltage": "Durchschnittsspannung",
    "avg_pf": "Durchschnittlicher Leistungsfaktor",
    "energy_imported": "Importierte Energie",
    "energy_exported": "Exportierte Energie",
    "total_energy": "Gesamtenergie",
    "sensor": "Sensor {n}",
    "power": "Leistung",
    "voltage": "Spannung",
    "current": "Strom",
    "power_factor": "Leistungsfaktor",
    "now": "jetzt",
    "today_by_hour": "Heute pro Stunde (kWh)",
    "graph_unavailable": "Das Diagramm für heute benötigt den Verlauf von Home Assistant, der gerade nicht verfügbar ist. Die Live-Messwerte oben funktionieren weiterhin.",
    "graph_collecting": "Diagramm für heute wird gesammelt — es füllt sich im Laufe des Tages.",
    "todays_total": "Heutige Summe",
    "projected_today": "Prognose heute {v}",
    "max_demand": "Maximaler Bedarf",
    "min_demand": "Minimaler Bedarf",
    "today": "heute",
    "cost_today": "Kosten heute",
    "projected": "Prognose {v}",
    "current_rate": "Aktueller Preis",
    "highlights": "Highlights",
    "no_entities": "Noch keine Eyedro-Messwerte gefunden. Fügen Sie zuerst die Eyedro-Integration hinzu oder wählen Sie die Entitäten im Editor dieser Karte, wenn Ihr Eyedro einen anderen Namen hat.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Eyedro-Energiemonitor mit Designauswahl: Highlights, Einfach oder Große Zahlen."
  },
  "it": {
    "unavailable": "Non disponibile",
    "design_highlights": "In evidenza — grafico, oggi, domanda",
    "design_simple": "Semplice — elenco delle letture",
    "design_big": "Numeri grandi — riquadri grandi",
    "design": "Design",
    "title_optional": "Titolo (opzionale)",
    "rate_label": "Tariffa elettrica per kWh (opzionale)",
    "currency": "Simbolo valuta",
    "entity_prefix": "Quale Eyedro — prefisso entità (opzionale)",
    "total_power_entity": "Entità potenza totale (sovrascrittura opzionale)",
    "energy_imported_entity": "Entità energia importata (sovrascrittura opzionale)",
    "rate_helper": "Lascia vuoto per nascondere i riquadri dei costi. La scheda non inventa mai un prezzo.",
    "prefix_helper": "Necessario solo con più di un Eyedro. Esempio: sensor.solar_",
    "total_power": "Potenza totale",
    "total_current": "Corrente totale",
    "avg_voltage": "Tensione media",
    "avg_pf": "Fattore di potenza medio",
    "energy_imported": "Energia importata",
    "energy_exported": "Energia esportata",
    "total_energy": "Energia totale",
    "sensor": "Sensore {n}",
    "power": "Potenza",
    "voltage": "Tensione",
    "current": "Corrente",
    "power_factor": "Fattore di potenza",
    "now": "ora",
    "today_by_hour": "Oggi per ora (kWh)",
    "graph_unavailable": "Il grafico di oggi richiede la cronologia di Home Assistant, al momento non disponibile. Le letture in tempo reale sopra funzionano comunque.",
    "graph_collecting": "Raccolta del grafico di oggi — si completa durante la giornata.",
    "todays_total": "Totale di oggi",
    "projected_today": "Proiezione di oggi {v}",
    "max_demand": "Domanda massima",
    "min_demand": "Domanda minima",
    "today": "oggi",
    "cost_today": "Costo di oggi",
    "projected": "Proiezione {v}",
    "current_rate": "Tariffa attuale",
    "highlights": "In evidenza",
    "no_entities": "Nessuna lettura Eyedro trovata. Aggiungi prima l'integrazione Eyedro, oppure scegli le entità nell'editor di questa scheda se il tuo Eyedro ha un altro nome.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Monitor di energia Eyedro con scelta di design: In evidenza, Semplice o Numeri grandi."
  },
  "pt": {
    "unavailable": "Indisponível",
    "design_highlights": "Destaques — gráfico, hoje, procura",
    "design_simple": "Simples — lista de leituras",
    "design_big": "Números grandes — blocos grandes",
    "design": "Design",
    "title_optional": "Título (opcional)",
    "rate_label": "Tarifa de eletricidade por kWh (opcional)",
    "currency": "Símbolo da moeda",
    "entity_prefix": "Qual Eyedro — prefixo de entidade (opcional)",
    "total_power_entity": "Entidade de potência total (substituição opcional)",
    "energy_imported_entity": "Entidade de energia importada (substituição opcional)",
    "rate_helper": "Deixe vazio para ocultar os blocos de custo. O cartão nunca inventa um preço.",
    "prefix_helper": "Só necessário com mais de um Eyedro. Exemplo: sensor.solar_",
    "total_power": "Potência total",
    "total_current": "Corrente total",
    "avg_voltage": "Tensão média",
    "avg_pf": "Fator de potência médio",
    "energy_imported": "Energia importada",
    "energy_exported": "Energia exportada",
    "total_energy": "Energia total",
    "sensor": "Sensor {n}",
    "power": "Potência",
    "voltage": "Tensão",
    "current": "Corrente",
    "power_factor": "Fator de potência",
    "now": "agora",
    "today_by_hour": "Hoje por hora (kWh)",
    "graph_unavailable": "O gráfico de hoje precisa do histórico do Home Assistant, que não está disponível agora. As leituras em tempo real acima continuam a funcionar.",
    "graph_collecting": "A recolher o gráfico de hoje — vai sendo preenchido ao longo do dia.",
    "todays_total": "Total de hoje",
    "projected_today": "Projeção de hoje {v}",
    "max_demand": "Procura máxima",
    "min_demand": "Procura mínima",
    "today": "hoje",
    "cost_today": "Custo de hoje",
    "projected": "Projeção {v}",
    "current_rate": "Tarifa atual",
    "highlights": "Destaques",
    "no_entities": "Ainda não foram encontradas leituras Eyedro. Adicione primeiro a integração Eyedro ou escolha as entidades no editor deste cartão se o seu Eyedro tiver outro nome.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Monitor de energia Eyedro com escolha de designs: Destaques, Simples ou Números grandes."
  },
  "nl": {
    "unavailable": "Niet beschikbaar",
    "design_highlights": "Hoogtepunten — grafiek, vandaag, vraag",
    "design_simple": "Eenvoudig — lijst met metingen",
    "design_big": "Grote cijfers — grote tegels",
    "design": "Ontwerp",
    "title_optional": "Titel (optioneel)",
    "rate_label": "Elektriciteitstarief per kWh (optioneel)",
    "currency": "Valutasymbool",
    "entity_prefix": "Welke Eyedro — entiteitprefix (optioneel)",
    "total_power_entity": "Entiteit totaal vermogen (optionele overschrijving)",
    "energy_imported_entity": "Entiteit geïmporteerde energie (optionele overschrijving)",
    "rate_helper": "Laat leeg om de kostentegels te verbergen. De kaart verzint nooit een prijs.",
    "prefix_helper": "Alleen nodig bij meer dan één Eyedro. Voorbeeld: sensor.solar_",
    "total_power": "Totaal vermogen",
    "total_current": "Totale stroom",
    "avg_voltage": "Gemiddelde spanning",
    "avg_pf": "Gemiddelde vermogensfactor",
    "energy_imported": "Geïmporteerde energie",
    "energy_exported": "Geëxporteerde energie",
    "total_energy": "Totale energie",
    "sensor": "Sensor {n}",
    "power": "Vermogen",
    "voltage": "Spanning",
    "current": "Stroom",
    "power_factor": "Vermogensfactor",
    "now": "nu",
    "today_by_hour": "Vandaag per uur (kWh)",
    "graph_unavailable": "De grafiek van vandaag heeft de geschiedenis van Home Assistant nodig, die nu niet beschikbaar is. De live metingen hierboven werken nog steeds.",
    "graph_collecting": "Grafiek van vandaag wordt verzameld — deze vult zich in de loop van de dag.",
    "todays_total": "Totaal van vandaag",
    "projected_today": "Projectie vandaag {v}",
    "max_demand": "Maximale vraag",
    "min_demand": "Minimale vraag",
    "today": "vandaag",
    "cost_today": "Kosten vandaag",
    "projected": "Projectie {v}",
    "current_rate": "Huidig tarief",
    "highlights": "Hoogtepunten",
    "no_entities": "Nog geen Eyedro-metingen gevonden. Voeg eerst de Eyedro-integratie toe, of kies de entiteiten in de editor van deze kaart als je Eyedro een andere naam heeft.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Eyedro-energiemonitor met keuze uit ontwerpen: Hoogtepunten, Eenvoudig of Grote cijfers."
  },
  "pl": {
    "unavailable": "Niedostępne",
    "design_highlights": "Wyróżnione — wykres, dziś, zapotrzebowanie",
    "design_simple": "Prosty — lista odczytów",
    "design_big": "Duże liczby — duże kafelki",
    "design": "Projekt",
    "title_optional": "Tytuł (opcjonalnie)",
    "rate_label": "Stawka za energię elektryczną za kWh (opcjonalnie)",
    "currency": "Symbol waluty",
    "entity_prefix": "Który Eyedro — prefiks encji (opcjonalnie)",
    "total_power_entity": "Encja mocy całkowitej (opcjonalne nadpisanie)",
    "energy_imported_entity": "Encja energii importowanej (opcjonalne nadpisanie)",
    "rate_helper": "Zostaw puste, aby ukryć kafelki kosztów. Karta nigdy nie wymyśla ceny.",
    "prefix_helper": "Potrzebne tylko przy więcej niż jednym Eyedro. Przykład: sensor.solar_",
    "total_power": "Moc całkowita",
    "total_current": "Prąd całkowity",
    "avg_voltage": "Średnie napięcie",
    "avg_pf": "Średni współczynnik mocy",
    "energy_imported": "Energia importowana",
    "energy_exported": "Energia eksportowana",
    "total_energy": "Energia całkowita",
    "sensor": "Czujnik {n}",
    "power": "Moc",
    "voltage": "Napięcie",
    "current": "Prąd",
    "power_factor": "Współczynnik mocy",
    "now": "teraz",
    "today_by_hour": "Dziś według godzin (kWh)",
    "graph_unavailable": "Wykres na dziś wymaga historii Home Assistant, która jest teraz niedostępna. Odczyty na żywo powyżej nadal działają.",
    "graph_collecting": "Zbieranie wykresu na dziś — wypełnia się w ciągu dnia.",
    "todays_total": "Suma na dziś",
    "projected_today": "Prognoza na dziś {v}",
    "max_demand": "Maksymalne zapotrzebowanie",
    "min_demand": "Minimalne zapotrzebowanie",
    "today": "dziś",
    "cost_today": "Koszt dziś",
    "projected": "Prognoza {v}",
    "current_rate": "Aktualna stawka",
    "highlights": "Wyróżnione",
    "no_entities": "Nie znaleziono jeszcze odczytów Eyedro. Najpierw dodaj integrację Eyedro albo wybierz encje w edytorze tej karty, jeśli twój Eyedro ma inną nazwę.",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Monitor energii Eyedro z wyborem projektów: Wyróżnione, Prosty lub Duże liczby."
  },
  "ja": {
    "unavailable": "利用不可",
    "design_highlights": "ハイライト — グラフ、今日、需要",
    "design_simple": "シンプル — 測定値のリスト",
    "design_big": "大きな数字 — 大きなタイル",
    "design": "デザイン",
    "title_optional": "タイトル（任意）",
    "rate_label": "kWh あたりの電気料金（任意）",
    "currency": "通貨記号",
    "entity_prefix": "どの Eyedro か — エンティティのプレフィックス（任意）",
    "total_power_entity": "合計電力エンティティ（任意の上書き）",
    "energy_imported_entity": "インポートエネルギーエンティティ（任意の上書き）",
    "rate_helper": "空欄にするとコストタイルが非表示になります。カードが価格を捏造することはありません。",
    "prefix_helper": "Eyedro が複数ある場合のみ必要です。例: sensor.solar_",
    "total_power": "合計電力",
    "total_current": "合計電流",
    "avg_voltage": "平均電圧",
    "avg_pf": "平均力率",
    "energy_imported": "インポートエネルギー",
    "energy_exported": "エクスポートエネルギー",
    "total_energy": "合計エネルギー",
    "sensor": "センサー {n}",
    "power": "電力",
    "voltage": "電圧",
    "current": "電流",
    "power_factor": "力率",
    "now": "現在",
    "today_by_hour": "今日の時間別 (kWh)",
    "graph_unavailable": "今日のグラフには Home Assistant の履歴が必要ですが、現在利用できません。上のライブ測定値は引き続き動作します。",
    "graph_collecting": "今日のグラフを収集中です — 日が進むにつれて埋まっていきます。",
    "todays_total": "今日の合計",
    "projected_today": "今日の予測 {v}",
    "max_demand": "最大需要",
    "min_demand": "最小需要",
    "today": "今日",
    "cost_today": "今日のコスト",
    "projected": "予測 {v}",
    "current_rate": "現在の単価",
    "highlights": "ハイライト",
    "no_entities": "Eyedro の測定値がまだ見つかりません。まず Eyedro 統合を追加するか、Eyedro の名前が異なる場合はこのカードのエディターでエンティティを選択してください。",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "デザインを選べる Eyedro エネルギーモニター: ハイライト、シンプル、大きな数字。"
  },
  "zh-Hans": {
    "unavailable": "不可用",
    "design_highlights": "亮点 — 图表、今日、需求",
    "design_simple": "简单 — 读数列表",
    "design_big": "大数字 — 大图块",
    "design": "设计",
    "title_optional": "标题（可选）",
    "rate_label": "每 kWh 电价（可选）",
    "currency": "货币符号",
    "entity_prefix": "哪个 Eyedro — 实体前缀（可选）",
    "total_power_entity": "总功率实体（可选覆盖）",
    "energy_imported_entity": "导入电量实体（可选覆盖）",
    "rate_helper": "留空可隐藏费用图块。此卡片绝不会编造价格。",
    "prefix_helper": "仅在有多个 Eyedro 时需要。例如：sensor.solar_",
    "total_power": "总功率",
    "total_current": "总电流",
    "avg_voltage": "平均电压",
    "avg_pf": "平均功率因数",
    "energy_imported": "导入电量",
    "energy_exported": "导出电量",
    "total_energy": "总电量",
    "sensor": "传感器 {n}",
    "power": "功率",
    "voltage": "电压",
    "current": "电流",
    "power_factor": "功率因数",
    "now": "现在",
    "today_by_hour": "今日逐小时 (kWh)",
    "graph_unavailable": "今日图表需要 Home Assistant 历史记录，目前不可用。上面的实时读数仍可工作。",
    "graph_collecting": "正在收集今日图表 — 它会随着一天的推移逐渐填满。",
    "todays_total": "今日总计",
    "projected_today": "今日预测 {v}",
    "max_demand": "最大需求",
    "min_demand": "最小需求",
    "today": "今日",
    "cost_today": "今日费用",
    "projected": "预测 {v}",
    "current_rate": "当前电价",
    "highlights": "亮点",
    "no_entities": "尚未找到 Eyedro 读数。请先添加 Eyedro 集成，或如果你的 Eyedro 名称不同，在此卡片的编辑器中选择实体。",
    "axis": [
      "0:00",
      "6:00",
      "12:00",
      "18:00",
      "0:00"
    ],
    "description": "Eyedro 能源监测器，可选设计：亮点、简单或大数字。"
  }
};

function localize(language) {
  const raw = String(language || "en").replace("_", "-");
  if (STRINGS[raw]) return STRINGS[raw];
  const lower = raw.toLowerCase();
  if (lower.startsWith("zh")) return STRINGS["zh-Hans"];
  const base = lower.split("-")[0];
  return STRINGS[base] || STRINGS.en;
}

function num(value) {
  if (value === null || value === undefined) return null;
  const n = typeof value === "number" ? value : parseFloat(value);
  return Number.isFinite(n) ? n : null;
}

function fmt(value, digits, unavailable) {
  const n = num(value);
  if (n === null) return unavailable || "Unavailable";
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

/* Normalise one history series from history/history_during_period.
 * Points arrive either compact ({s, lu}) or full ({state,
 * last_changed/last_updated}); unavailable/unknown rows are dropped. */
function parseHistoryPoints(series) {
  if (!Array.isArray(series)) return [];
  const points = [];
  for (const row of series) {
    if (!row || typeof row !== "object") continue;
    const value = num(row.s !== undefined ? row.s : row.state);
    if (value === null) continue;
    let t = null;
    if (typeof row.lu === "number") t = row.lu * 1000;
    else if (typeof row.lc === "number") t = row.lc * 1000;
    else {
      const raw = row.last_changed || row.last_updated;
      const parsed = raw ? Date.parse(raw) : NaN;
      if (Number.isFinite(parsed)) t = parsed;
    }
    if (t === null || !Number.isFinite(t)) continue;
    points.push({ t, v: value });
  }
  points.sort((a, b) => a.t - b.t);
  return points;
}

/* Delta of a cumulative (total_increasing) series between two values,
 * tolerating a reset: if the counter went backwards it restarted,
 * so the current value itself is what accumulated since the reset. */
function counterDelta(previous, current) {
  if (previous === null || current === null) return null;
  return current >= previous ? current - previous : current;
}

/* Energy used in each hour of today, from cumulative-kWh points.
 * Returns 24 numbers (kWh per local hour). The value at an hour
 * boundary is the last point at or before it; hours with no data
 * yet stay 0 and are flagged by the caller via points length. */
function hourlyEnergy(points, dayStartMs) {
  const hours = new Array(24).fill(0);
  if (!points.length) return hours;
  const valueAt = (t) => {
    let result = null;
    for (const p of points) {
      if (p.t <= t) result = p.v;
      else break;
    }
    return result;
  };
  for (let h = 0; h < 24; h++) {
    const start = valueAt(dayStartMs + h * 3600000);
    const end = valueAt(dayStartMs + (h + 1) * 3600000);
    const delta = counterDelta(start, end);
    hours[h] = delta === null ? 0 : Math.max(0, delta);
  }
  return hours;
}

/* Today's total from cumulative points: first value at/before
 * midnight (or first point today) to the latest value. */
function todayDelta(points, dayStartMs) {
  if (!points.length) return null;
  let baseline = null;
  for (const p of points) {
    if (p.t <= dayStartMs) baseline = p.v;
    else break;
  }
  if (baseline === null) baseline = points[0].v;
  const latest = points[points.length - 1].v;
  const delta = counterDelta(baseline, latest);
  return delta === null ? null : Math.max(0, delta);
}

/* Plain projection: today so far scaled by the fraction of the day
 * elapsed. Early-morning projections are wild, so under one hour
 * elapsed we decline to project. */
function projectToday(todayKwh, nowMs, dayStartMs) {
  if (todayKwh === null || todayKwh === undefined) return null;
  const elapsed = nowMs - dayStartMs;
  if (elapsed < 3600000) return null;
  const fraction = Math.min(1, elapsed / 86400000);
  if (fraction <= 0) return null;
  return todayKwh / fraction;
}

function minMax(points) {
  if (!points.length) return { min: null, max: null };
  let min = Infinity;
  let max = -Infinity;
  for (const p of points) {
    if (p.v < min) min = p.v;
    if (p.v > max) max = p.v;
  }
  return { min, max };
}

/* Long-term/short-term statistics rows from
 * recorder/statistics_during_period: {start, end, change, min, max}.
 * start/end may be ms timestamps or ISO strings. This is what the
 * Energy dashboard and utility-meter cards use: one small row per
 * period instead of every recorded state (our 10 s poll would be
 * ~8,600 raw points a day). */
function parseStatistics(rows) {
  if (!Array.isArray(rows)) return [];
  const out = [];
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    let t = null;
    if (typeof row.start === "number") t = row.start;
    else if (row.start) {
      const parsed = Date.parse(row.start);
      if (Number.isFinite(parsed)) t = parsed;
    }
    if (t === null) continue;
    out.push({
      t,
      change: num(row.change),
      min: num(row.min),
      max: num(row.max),
      mean: num(row.mean),
      state: num(row.state),
    });
  }
  out.sort((a, b) => a.t - b.t);
  return out;
}

function hourlyFromStatistics(rows, dayStartMs) {
  const hours = new Array(24).fill(0);
  for (const row of rows) {
    if (row.change === null) continue;
    const h = Math.floor((row.t - dayStartMs) / 3600000);
    if (h >= 0 && h < 24) hours[h] += Math.max(0, row.change);
  }
  return hours;
}

function todayFromStatistics(rows) {
  let total = null;
  for (const row of rows) {
    if (row.change === null) continue;
    total = (total === null ? 0 : total) + Math.max(0, row.change);
  }
  return total;
}

function demandFromStatistics(rows) {
  let min = null;
  let max = null;
  for (const row of rows) {
    if (row.min !== null) min = min === null ? row.min : Math.min(min, row.min);
    if (row.max !== null) max = max === null ? row.max : Math.max(max, row.max);
  }
  return { min, max };
}

/* Find this integration's entities in hass.states.
 * Strategy: locate total_power candidates by entity_id suffix, pick
 * the group (common prefix) — first group unless entity_prefix or
 * overrides say otherwise — then take every sibling in that group.
 * Friendly-name matching is a fallback for renamed entities. */
function discoverEntities(states, config) {
  const cfg = config || {};
  const overrides = { ...(cfg.entities || {}) };
  if (cfg.total_power_entity) overrides.total_power = cfg.total_power_entity;
  if (cfg.energy_imported_entity)
    overrides.energy_imported = cfg.energy_imported_entity;
  const ids = Object.keys(states || {}).filter((id) =>
    id.startsWith("sensor.")
  );
  const bySuffix = (suffix) =>
    ids.filter((id) => id.endsWith("_" + suffix) || id === "sensor." + suffix);

  let prefix = cfg.entity_prefix || null;
  if (!prefix && overrides.total_power) {
    const id = overrides.total_power;
    if (id.endsWith("_total_power")) prefix = id.slice(0, -"total_power".length);
  }
  if (!prefix) {
    const candidates = bySuffix("total_power").sort();
    if (candidates.length) {
      const id = candidates[0];
      prefix = id.slice(0, id.length - "total_power".length);
    }
  }

  const found = {};
  for (const key of AGGREGATE_KEYS) {
    if (overrides[key]) found[key] = overrides[key];
    else if (prefix && states[prefix + key]) found[key] = prefix + key;
    else {
      const matches = bySuffix(key).sort();
      if (matches.length) found[key] = matches[0];
    }
  }

  // Per-channel entities in the same group: <prefix>channel_<n>_<key>
  const channels = {};
  if (prefix) {
    for (const id of ids) {
      if (!id.startsWith(prefix + "channel_")) continue;
      const m = id
        .slice(prefix.length)
        .match(/^channel_(\d+)_(power|voltage|current|power_factor)$/);
      if (!m) continue;
      const n = parseInt(m[1], 10);
      channels[n] = channels[n] || {};
      channels[n][m[2]] = id;
    }
  }
  found.channels = Object.keys(channels)
    .map((n) => parseInt(n, 10))
    .sort((a, b) => a - b)
    .map((n) => ({ n, ...channels[n] }));
  found.prefix = prefix;
  return found;
}

const EyedroCardHelpers = {
  num,
  fmt,
  parseHistoryPoints,
  counterDelta,
  hourlyEnergy,
  todayDelta,
  projectToday,
  minMax,
  parseStatistics,
  hourlyFromStatistics,
  todayFromStatistics,
  demandFromStatistics,
  discoverEntities,
  localize,
  STRINGS,
};
if (typeof module !== "undefined" && module.exports) {
  module.exports = EyedroCardHelpers;
}

/* ------------------------------------------------------------------ */
/* Card element                                                        */
/* ------------------------------------------------------------------ */

const DESIGNS = ["highlights", "simple", "big"];

function esc(text) {
  return String(text === null || text === undefined ? "" : text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const BaseElement =
  typeof HTMLElement !== "undefined" ? HTMLElement : class {};

class EyedroCard extends BaseElement {
  constructor() {
    super();
    if (this.attachShadow) this.attachShadow({ mode: "open" });
    this._config = { design: "highlights" };
    this._hass = null;
    this._history = null; // {key, at, power: points, imported: points}
    this._historyLoading = false;
  }

  static getConfigForm(hass) {
    const t = localize(hass && hass.language);
    return {
      schema: [
        {
          name: "design",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "highlights", label: t.design_highlights },
                { value: "simple", label: t.design_simple },
                { value: "big", label: t.design_big },
              ],
            },
          },
        },
        { name: "title", selector: { text: {} } },
        {
          type: "grid",
          name: "",
          schema: [
            {
              name: "rate",
              selector: { number: { min: 0, step: 0.0001, mode: "box" } },
            },
            { name: "currency", selector: { text: {} } },
          ],
        },
        { name: "entity_prefix", selector: { text: {} } },
        {
          name: "total_power_entity",
          selector: { entity: { domain: "sensor", device_class: "power" } },
        },
        {
          name: "energy_imported_entity",
          selector: { entity: { domain: "sensor", device_class: "energy" } },
        },
      ],
      computeLabel: (schema) =>
        ({
          design: t.design,
          title: t.title_optional,
          rate: t.rate_label,
          currency: t.currency,
          entity_prefix: t.entity_prefix,
          total_power_entity: t.total_power_entity,
          energy_imported_entity: t.energy_imported_entity,
        })[schema.name],
      computeHelper: (schema) =>
        ({
          rate: t.rate_helper,
          entity_prefix: t.prefix_helper,
        })[schema.name],
    };
  }

  static getStubConfig(hass, entities) {
    const stub = { design: "highlights" };
    const mine = (entities || []).find((id) =>
      id.endsWith("_total_power")
    );
    if (mine) stub.total_power_entity = mine;
    return stub;
  }

  setConfig(config) {
    const cfg = { ...(config || {}) };
    if (!DESIGNS.includes(cfg.design)) cfg.design = "highlights";
    this._config = cfg;
    this._history = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
    this._maybeFetchHistory();
  }

  getCardSize() {
    return this._config.design === "simple" ? 6 : 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: 8, min_rows: 4 };
  }

  /* -- state helpers ------------------------------------------------ */

  _t() {
    return localize(this._hass && this._hass.language);
  }

  _fmt(value, digits) {
    return fmt(value, digits, this._t().unavailable);
  }

  _entities() {
    if (!this._hass) return { channels: [] };
    return discoverEntities(this._hass.states, this._config);
  }

  _value(entityId) {
    if (!entityId || !this._hass) return null;
    const state = this._hass.states[entityId];
    if (!state) return null;
    return num(state.state);
  }

  _unit(entityId, fallback) {
    const state = entityId && this._hass && this._hass.states[entityId];
    const unit =
      state && state.attributes && state.attributes.unit_of_measurement;
    return unit || fallback;
  }

  /* Power in watts, whatever unit the entity currently reports. */
  _powerW(entityId) {
    const value = this._value(entityId);
    if (value === null) return null;
    return this._unit(entityId, "W") === "kW" ? value * 1000 : value;
  }

  /* -- history (Highlights only, throttled) ------------------------- */

  _maybeFetchHistory() {
    if (!this._hass || this._config.design !== "highlights") return;
    if (this._historyLoading) return;
    const entities = this._entities();
    const wanted = [entities.total_power, entities.energy_imported].filter(
      Boolean
    );
    if (!wanted.length) return;
    const now = new Date();
    const dayStart = new Date(now);
    dayStart.setHours(0, 0, 0, 0);
    const key = wanted.join(",") + "|" + dayStart.toDateString();
    const fresh =
      this._history &&
      this._history.key === key &&
      Date.now() - this._history.at < 5 * 60 * 1000;
    if (fresh) return;

    this._historyLoading = true;
    const scale =
      this._unit(entities.total_power, "W") === "kW" ? 1000 : 1;
    const finish = (data) => {
      this._history = { key, at: Date.now(), dayStartMs: dayStart.getTime(), ...data };
      this._historyLoading = false;
      this._render();
    };

    // First choice: recorder statistics, like the Energy dashboard
    // and utility-meter cards. 5-minute rows (change for energy,
    // min/max for power) are a few hundred small rows a day, versus
    // thousands of raw states from a 10-second poll.
    this._hass
      .callWS({
        type: "recorder/statistics_during_period",
        start_time: dayStart.toISOString(),
        end_time: now.toISOString(),
        statistic_ids: wanted,
        period: "5minute",
        types: ["change", "min", "max"],
      })
      .then((result) => {
        const importedStats = parseStatistics(
          (result && result[entities.energy_imported]) || []
        );
        const powerStats = parseStatistics(
          (result && result[entities.total_power]) || []
        ).map((row) => ({
          ...row,
          min: row.min === null ? null : row.min * scale,
          max: row.max === null ? null : row.max * scale,
        }));
        if (importedStats.length || powerStats.length) {
          finish({ importedStats, powerStats, power: [], imported: [] });
          return null;
        }
        // No statistics yet (brand-new install): fall back to raw
        // history for today.
        return this._hass.callWS({
          type: "history/history_during_period",
          start_time: dayStart.toISOString(),
          end_time: now.toISOString(),
          entity_ids: wanted,
          include_start_time_state: true,
          significant_changes_only: false,
          minimal_response: true,
          no_attributes: true,
        });
      })
      .then((result) => {
        if (!result) return; // statistics path already finished
        const series = (id) => parseHistoryPoints((result && result[id]) || []);
        finish({
          importedStats: [],
          powerStats: [],
          power: series(entities.total_power).map((pt) => ({
            t: pt.t,
            v: pt.v * scale,
          })),
          imported: series(entities.energy_imported),
        });
      })
      .catch(() => {
        // No recorder/history: Highlights shows live values and a
        // plain empty state for the graph. Cache the failure briefly
        // so we do not hammer the websocket on every state change.
        finish({
          importedStats: [],
          powerStats: [],
          power: [],
          imported: [],
          failed: true,
        });
      });
  }

  /* -- rendering ---------------------------------------------------- */

  _render() {
    if (!this.shadowRoot) return;
    const design = this._config.design;
    const body =
      design === "simple"
        ? this._renderSimple()
        : design === "big"
          ? this._renderBig()
          : this._renderHighlights();
    this.shadowRoot.innerHTML = `
      <style>${EyedroCard._styles()}</style>
      <ha-card>
        <div class="wrap">
          <div class="title">${esc(this._config.title || "Eyedro")}</div>
          ${body}
        </div>
      </ha-card>`;
  }

  static _styles() {
    return `
      :host { display: block; }
      ha-card { height: 100%; }
      .wrap { padding: 16px; color: var(--primary-text-color);
        font-family: var(--paper-font-body1_-_font-family, inherit); }
      .title { font-size: 20px; font-weight: 500; margin-bottom: 12px; }
      .muted { color: var(--secondary-text-color); }
      .row { display: flex; justify-content: space-between; gap: 12px;
        padding: 7px 0; border-bottom: 1px solid var(--divider-color); }
      .row:last-child { border-bottom: none; }
      .section { margin: 14px 0 4px; font-size: 12px; font-weight: 600;
        letter-spacing: .05em; text-transform: uppercase;
        color: var(--secondary-text-color); }
      .tiles { display: grid; grid-template-columns: repeat(auto-fit,
        minmax(130px, 1fr)); gap: 10px; }
      .tile { background: var(--secondary-background-color);
        border-radius: 12px; padding: 12px; min-width: 0; }
      .tile .label { font-size: 12px; color: var(--secondary-text-color); }
      .tile .value { font-size: 24px; font-weight: 600; margin-top: 2px;
        overflow-wrap: anywhere; }
      .tile .sub { font-size: 12px; color: var(--secondary-text-color); }
      .live { display: flex; align-items: baseline; gap: 10px;
        flex-wrap: wrap; margin-bottom: 12px; }
      .live .value { font-size: 40px; font-weight: 700; line-height: 1; }
      .bar-track { height: 10px; border-radius: 5px; overflow: hidden;
        background: var(--secondary-background-color); margin: 6px 0 14px; }
      .bar-fill { height: 100%; background: var(--primary-color);
        transition: width .4s ease; }
      .graph { display: flex; align-items: flex-end; gap: 2px;
        height: 110px; margin-top: 8px; }
      .graph .col { flex: 1 1 0; min-width: 0; display: flex;
        flex-direction: column; justify-content: flex-end; height: 100%; }
      .graph .bar { background: var(--primary-color); border-radius: 2px 2px 0 0;
        min-height: 1px; }
      .axis { display: flex; justify-content: space-between;
        font-size: 11px; color: var(--secondary-text-color); margin-top: 4px; }
      .empty { padding: 18px 0; color: var(--secondary-text-color); }
    `;
  }

  _row(label, valueText) {
    return `<div class="row"><span>${esc(label)}</span><b>${esc(valueText)}</b></div>`;
  }

  _tile(label, valueText, sub) {
    return `<div class="tile"><div class="label">${esc(label)}</div>
      <div class="value">${esc(valueText)}</div>
      ${sub ? `<div class="sub">${esc(sub)}</div>` : ""}</div>`;
  }

  _renderSimple() {
    const t = this._t();
    const e = this._entities();
    if (!e.total_power && !e.channels.length) return this._noEntities();
    let html = "";
    html += this._row(t.total_power, `${this._fmt(this._powerW(e.total_power), 0)} W`);
    html += this._row(t.total_current, `${this._fmt(this._value(e.total_current), 2)} A`);
    html += this._row(
      t.avg_voltage,
      `${this._fmt(this._value(e.average_voltage), 1)} V`
    );
    html += this._row(
      t.avg_pf,
      `${this._fmt(this._value(e.average_power_factor), 2)} %`
    );
    html += this._row(
      t.energy_imported,
      `${this._fmt(this._value(e.energy_imported), 3)} kWh`
    );
    html += this._row(
      t.energy_exported,
      `${this._fmt(this._value(e.energy_exported), 3)} kWh`
    );
    html += this._row(t.total_energy, `${this._fmt(this._value(e.total_energy), 2)} kWh`);
    for (const ch of e.channels) {
      html += `<div class="section">${esc(t.sensor.replace("{n}", ch.n))}</div>`;
      html += this._row(t.power, `${this._fmt(this._powerW(ch.power), 0)} W`);
      html += this._row(t.voltage, `${this._fmt(this._value(ch.voltage), 1)} V`);
      html += this._row(t.current, `${this._fmt(this._value(ch.current), 2)} A`);
      html += this._row(t.power_factor, `${this._fmt(this._value(ch.power_factor), 1)} %`);
    }
    return html;
  }

  _renderBig() {
    const t = this._t();
    const e = this._entities();
    if (!e.total_power && !e.channels.length) return this._noEntities();
    const powerW = this._powerW(e.total_power);
    const tiles = [
      this._tile(
        t.total_power,
        powerW === null ? t.unavailable : `${this._fmt(powerW / 1000, 3)} kW`,
        powerW === null ? "" : `${this._fmt(powerW, 0)} W`
      ),
      this._tile(t.energy_imported, `${this._fmt(this._value(e.energy_imported), 2)} kWh`),
      this._tile(t.energy_exported, `${this._fmt(this._value(e.energy_exported), 2)} kWh`),
      this._tile(t.total_energy, `${this._fmt(this._value(e.total_energy), 2)} kWh`),
      this._tile(t.avg_voltage, `${this._fmt(this._value(e.average_voltage), 1)} V`),
      this._tile(t.total_current, `${this._fmt(this._value(e.total_current), 2)} A`),
    ];
    return `<div class="tiles">${tiles.join("")}</div>`;
  }

  _renderHighlights() {
    const t = this._t();
    const e = this._entities();
    if (!e.total_power && !e.channels.length) return this._noEntities();
    const powerW = this._powerW(e.total_power);
    const history = this._history;
    const dayStartMs = history
      ? history.dayStartMs
      : new Date().setHours(0, 0, 0, 0);
    const importedPoints = history ? history.imported : [];
    const powerPoints = history ? history.power : [];

    const importedStats = history ? history.importedStats || [] : [];
    const powerStats = history ? history.powerStats || [] : [];
    const statsToday = todayFromStatistics(importedStats);
    const todayKwh =
      statsToday !== null ? statsToday : todayDelta(importedPoints, dayStartMs);
    const projected = projectToday(todayKwh, Date.now(), dayStartMs);
    const statsDemand = demandFromStatistics(powerStats);
    const demand =
      statsDemand.max !== null ? statsDemand : minMax(powerPoints);
    const rate = num(this._config.rate);
    const currency = this._config.currency || "$";

    // Live bar scaled to today's peak (at least 1 kW full scale).
    const scaleW = Math.max(1000, demand.max || 0, Math.abs(powerW || 0));
    const fill =
      powerW === null
        ? 0
        : Math.min(100, Math.max(0, (Math.abs(powerW) / scaleW) * 100));

    let html = `
      <div class="live">
        <span class="value">${
          powerW === null ? t.unavailable : `${this._fmt(powerW / 1000, 3)} kW`
        }</span>
        <span class="muted">${esc(t.now)}${
          powerW === null ? "" : ` · ${this._fmt(powerW, 0)} W`
        }</span>
      </div>
      <div class="bar-track"><div class="bar-fill" style="width:${fill}%"></div></div>`;

    // Hourly bars for today.
    const hours = importedStats.length
      ? hourlyFromStatistics(importedStats, dayStartMs)
      : hourlyEnergy(importedPoints, dayStartMs);
    const peakHour = Math.max(...hours, 0);
    if ((importedStats.length || importedPoints.length) && peakHour > 0) {
      const cols = hours
        .map((kwh, h) => {
          const height = Math.max(1, (kwh / peakHour) * 100);
          return `<div class="col" title="${h}:00 — ${this._fmt(kwh, 3)} kWh">
            <div class="bar" style="height:${height}%"></div></div>`;
        })
        .join("");
      html += `<div class="section">${esc(t.today_by_hour)}</div>
        <div class="graph">${cols}</div>
        <div class="axis">${t.axis
          .map((label) => `<span>${esc(label)}</span>`)
          .join("")}</div>`;
    } else {
      html += `<div class="empty">${
        history && history.failed
          ? esc(t.graph_unavailable)
          : esc(t.graph_collecting)
      }</div>`;
    }

    const tiles = [
      this._tile(
        t.todays_total,
        todayKwh === null ? t.unavailable : `${this._fmt(todayKwh, 3)} kWh`,
        projected === null
          ? ""
          : t.projected_today.replace("{v}", `${this._fmt(projected, 3)} kWh`)
      ),
      this._tile(
        t.max_demand,
        demand.max === null ? t.unavailable : `${this._fmt(demand.max / 1000, 3)} kW`,
        t.today
      ),
      this._tile(
        t.min_demand,
        demand.min === null ? t.unavailable : `${this._fmt(demand.min / 1000, 3)} kW`,
        t.today
      ),
    ];
    if (rate !== null && rate > 0) {
      tiles.push(
        this._tile(
          t.cost_today,
          todayKwh === null
            ? t.unavailable
            : `${currency}${this._fmt(todayKwh * rate, 2)}`,
          projected === null
            ? ""
            : t.projected.replace("{v}", `${currency}${this._fmt(projected * rate, 2)}`)
        ),
        this._tile(t.current_rate, `${currency}${this._fmt(rate, 4)}/kWh`)
      );
    }
    html += `<div class="section">${esc(t.highlights)}</div>
      <div class="tiles">${tiles.join("")}</div>`;
    return html;
  }

  _noEntities() {
    return `<div class="empty">${esc(this._t().no_entities)}</div>`;
  }
}

/* ------------------------------------------------------------------ */
/* Registration (browser only; guarded for node tests)                 */
/* ------------------------------------------------------------------ */

if (typeof window !== "undefined" && window.customElements) {
  try {
    if (!customElements.get("eyedro-card")) {
      customElements.define("eyedro-card", EyedroCard);
    }
  } catch (err) {
    // Another copy already defined it (scoped registry swap); the
    // existing definition is the same card.
  }
  window.customCards = window.customCards || [];
  if (!window.customCards.some((card) => card.type === "eyedro-card")) {
    window.customCards.push({
      type: "eyedro-card",
      name: "Eyedro",
      description: localize(
        typeof navigator !== "undefined" ? navigator.language : "en"
      ).description,
      preview: true,
      getEntitySuggestion: (hass, entityId) => {
        if (!entityId.endsWith("_total_power")) return null;
        return {
          config: {
            type: "custom:eyedro-card",
            design: "highlights",
            total_power_entity: entityId,
          },
        };
      },
    });
  }
}
