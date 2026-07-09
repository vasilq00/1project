(function () {
  function onReady(callback) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", callback);
      return;
    }
    callback();
  }

  function parseJSON(text) {
    if (!text) {
      return {};
    }

    try {
      var parsed = JSON.parse(text);
      if (typeof parsed === "string") {
        return parseJSON(parsed);
      }
      return parsed || {};
    } catch (error) {
      console.warn("Не удалось прочитать chart_data:", error);
      return {};
    }
  }

  function firstDefined(row, keys) {
    if (!row || typeof row !== "object") {
      return undefined;
    }

    for (var i = 0; i < keys.length; i += 1) {
      if (row[keys[i]] !== undefined && row[keys[i]] !== null && row[keys[i]] !== "") {
        return row[keys[i]];
      }
    }
    return undefined;
  }

  function asNumber(value) {
    var number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function labelsAndValues(source, labelKeys, valueKeys) {
    if (!source) {
      return null;
    }

    if (Array.isArray(source.labels) && (Array.isArray(source.data) || Array.isArray(source.values))) {
      return {
        labels: source.labels,
        values: (source.data || source.values).map(asNumber).filter(function (value) { return value !== null; })
      };
    }

    var rows = source;
    if (!Array.isArray(rows)) {
      rows = source.items || source.rows || source.points || source.data || source.values;
    }

    if (!Array.isArray(rows) && typeof source === "object") {
      var metricKeys = ["avg_days", "min_days", "max_days", "average", "min", "max"];
      var metricLabels = ["Средний интервал", "Минимум", "Максимум", "Среднее", "Минимум", "Максимум"];
      var metricValues = [];
      var labels = [];

      metricKeys.forEach(function (key, index) {
        var value = asNumber(source[key]);
        if (value !== null) {
          labels.push(metricLabels[index]);
          metricValues.push(value);
        }
      });

      return metricValues.length ? { labels: labels, values: metricValues } : null;
    }

    if (!Array.isArray(rows)) {
      return null;
    }

    var resultLabels = [];
    var resultValues = [];

    rows.forEach(function (row, index) {
      if (typeof row === "number") {
        resultLabels.push(String(index + 1));
        resultValues.push(row);
        return;
      }

      if (typeof row === "string") {
        resultLabels.push(row);
        resultValues.push(1);
        return;
      }

      var label = firstDefined(row, labelKeys);
      var value = firstDefined(row, valueKeys);

      if (!label && (row.order_dow !== undefined || row.day !== undefined || row.hour !== undefined || row.order_hour_of_day !== undefined)) {
        var day = firstDefined(row, ["day_name", "weekday", "order_dow", "dow", "day"]);
        var hour = firstDefined(row, ["hour", "order_hour_of_day"]);
        label = String(day !== undefined ? day : "день") + ", " + String(hour !== undefined ? hour : "час") + ":00";
      }

      var numericValue = asNumber(value);
      if (label !== undefined && numericValue !== null) {
        resultLabels.push(String(label));
        resultValues.push(numericValue);
      }
    });

    return resultValues.length ? { labels: resultLabels, values: resultValues } : null;
  }

  function createChart(canvasId, cardKey, type, label, series, color) {
    var canvas = document.getElementById(canvasId);
    var card = document.querySelector("[data-chart-card=\"" + cardKey + "\"]");

    if (!canvas || !card || !series || !series.values.length || !window.Chart) {
      return;
    }

    card.classList.add("has-chart");

    new Chart(canvas, {
      type: type,
      data: {
        labels: series.labels,
        datasets: [{
          label: label,
          data: series.values,
          borderColor: color,
          backgroundColor: type === "line" ? "rgba(33, 130, 63, 0.14)" : color,
          borderWidth: 2,
          borderRadius: type === "bar" ? 8 : 0,
          tension: 0.32,
          fill: type === "line"
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: false
          },
          tooltip: {
            callbacks: {
              label: function (context) {
                return label + ": " + context.parsed.y;
              }
            }
          }
        },
        scales: {
          x: {
            grid: {
              display: false
            },
            ticks: {
              color: "#5c6d58",
              maxRotation: 0,
              autoSkip: true
            }
          },
          y: {
            beginAtZero: true,
            grid: {
              color: "rgba(219, 231, 212, 0.8)"
            },
            ticks: {
              color: "#5c6d58",
              precision: 0
            }
          }
        }
      }
    });
  }

  function initCharts() {
    var dataNode = document.getElementById("chart-data");
    if (!dataNode) {
      return;
    }

    if (!window.Chart) {
      console.warn("Chart.js не загружен. Проверьте CDN-подключение.");
      return;
    }

    Chart.defaults.font.family = "Inter, Segoe UI, Arial, sans-serif";
    Chart.defaults.color = "#152014";

    var chartData = parseJSON(dataNode.textContent);
    var rhythm = labelsAndValues(
      chartData.rhythm,
      ["label", "order_number", "period", "date", "name"],
      ["days_since_prior_order", "avg_days_between_orders", "min_days_between_orders", "max_days_between_orders", "days", "value", "count", "avg_days"]
    );
    var bestTime = labelsAndValues(
      chartData.best_order_time,
      ["label", "day_name", "weekday", "hour", "order_hour_of_day"],
      ["order_count", "count", "orders", "value"]
    );
    var forgottenProducts = labelsAndValues(
      chartData.forgotten_products,
      ["product_name", "name", "label"],
      ["score", "count", "order_count", "total_count", "times_bought", "value"]
    );

    createChart("rhythmChart", "rhythm", "line", "Дней между заказами", rhythm, "#21823f");
    createChart("bestOrderTimeChart", "best_order_time", "bar", "Количество заказов", bestTime, "#6aa51f");
    createChart("forgottenProductsChart", "forgotten_products", "bar", "Частота", forgottenProducts, "#2f9e73");
  }

  onReady(initCharts);
})();

