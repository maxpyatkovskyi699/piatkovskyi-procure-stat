document.addEventListener("DOMContentLoaded", () => {
  const dataElement = document.getElementById("analytics-chart-data");

  if (!dataElement || typeof Chart === "undefined") {
    return;
  }

  const parseJsonArray = (raw) => {
    try {
      const parsed = JSON.parse(raw || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  };

  const normalizeLabel = (value) =>
    String(value ?? "")
      .replace(/\s+/g, " ")
      .replace(/"{2,}$/g, '"')
      .trim();

  const companyLabels = parseJsonArray(dataElement.dataset.companyLabels).map(
    normalizeLabel,
  );
  const companyValues = parseJsonArray(dataElement.dataset.companyValues).map(
    (v) => Number(v) || 0,
  );

  const categoryLabels = parseJsonArray(dataElement.dataset.categoryLabels).map(
    normalizeLabel,
  );
  const categoryValues = parseJsonArray(dataElement.dataset.categoryValues).map(
    (v) => Number(v) || 0,
  );

  const isSmallScreen = () => window.innerWidth <= 640;

  const wrapLabel = (label, maxLength = 18) => {
    const words = String(label).split(/\s+/).filter(Boolean);
    const lines = [];
    let currentLine = "";

    for (const originalWord of words) {
      let word = originalWord;

      while (word.length > maxLength) {
        if (currentLine) {
          lines.push(currentLine);
          currentLine = "";
        }
        lines.push(`${word.slice(0, maxLength - 1)}…`);
        word = word.slice(maxLength - 1);
      }

      const candidate = currentLine ? `${currentLine} ${word}` : word;
      if (candidate.length > maxLength && currentLine) {
        lines.push(currentLine);
        currentLine = word;
      } else {
        currentLine = candidate;
      }
    }

    if (currentLine) {
      lines.push(currentLine);
    }

    return lines;
  };

  let companyChart = null;
  let categoryChart = null;

  const renderCompanyChart = () => {
    const companyCanvas = document.getElementById("companyChart");
    if (!companyCanvas || companyLabels.length === 0) return;

    const companyContainer = companyCanvas.parentElement;
    const mobile = isSmallScreen();
    const wrapLimit = mobile ? 18 : 34;

    const wrappedLabels = companyLabels.map((label) =>
      wrapLabel(label, wrapLimit),
    );

    if (companyContainer) {
      companyContainer.style.minWidth = "0";
      companyContainer.style.overflow = "visible";

      const rowHeights = wrappedLabels.map((lines) => {
        const lineCount = Array.isArray(lines) ? lines.length : 1;
        const lineHeight = mobile ? 14 : 16;
        return Math.max(mobile ? 44 : 38, lineCount * lineHeight + 14);
      });

      const totalHeight = rowHeights.reduce((sum, h) => sum + h, 0);
      companyContainer.style.height = `${Math.max(
        mobile ? 360 : 380,
        totalHeight + 56,
      )}px`;
    }

    if (companyChart) {
      companyChart.destroy();
    }

    companyChart = new Chart(companyCanvas, {
      type: "bar",
      data: {
        labels: wrappedLabels,
        datasets: [
          {
            label: "Procurements",
            data: companyValues,
            backgroundColor: "rgba(59, 130, 246, 0.75)",
            borderColor: "rgba(59, 130, 246, 1)",
            borderWidth: 1,
            borderRadius: 6,
            barThickness: mobile ? 14 : 18,
            maxBarThickness: 20,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        layout: {
          padding: {
            top: 8,
            bottom: 8,
            left: mobile ? 4 : 8,
            right: 12,
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              title: (items) => {
                const idx = items[0]?.dataIndex ?? -1;
                return idx >= 0 ? companyLabels[idx] : "";
              },
              label: (context) => ` ${context.parsed.x} procurements`,
            },
          },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: {
              precision: 0,
              font: { size: mobile ? 10 : 11 },
            },
            grid: { color: "rgba(148, 163, 184, 0.15)" },
          },
          y: {
            grid: { display: false },
            ticks: {
              autoSkip: false,
              padding: mobile ? 6 : 10,
              font: { size: mobile ? 10 : 11 },
            },
          },
        },
      },
    });
  };

  const renderCategoryChart = () => {
    const categoryCanvas = document.getElementById("categoryChart");
    if (!categoryCanvas || categoryLabels.length === 0) return;

    const categoryContainer = categoryCanvas.parentElement;
    const mobile = isSmallScreen();

    if (categoryContainer) {
      categoryContainer.style.minWidth = "0";
      const estimatedLegendHeight = mobile ? 230 : 130;
      categoryContainer.style.height = `${
        (mobile ? 240 : 270) + estimatedLegendHeight
      }px`;
    }

    if (categoryChart) {
      categoryChart.destroy();
    }

    categoryChart = new Chart(categoryCanvas, {
      type: "doughnut",
      data: {
        labels: categoryLabels,
        datasets: [
          {
            label: "Procurements",
            data: categoryValues,
            backgroundColor: [
              "#3B82F6",
              "#6366F1",
              "#8B5CF6",
              "#A855F7",
              "#EC4899",
              "#F97316",
              "#EAB308",
              "#14B8A6",
              "#06B6D4",
              "#64748B",
            ],
            borderColor: "#FFFFFF",
            borderWidth: 2,
            hoverOffset: 5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "65%",
        layout: {
          padding: {
            top: 8,
            bottom: 16,
            left: 8,
            right: 8,
          },
        },
        plugins: {
          legend: {
            position: "bottom",
            align: "center",
            labels: {
              usePointStyle: true,
              pointStyle: "circle",
              boxWidth: 8,
              boxHeight: 8,
              padding: mobile ? 10 : 14,
              font: { size: mobile ? 10 : 12 },
              generateLabels(chart) {
                const base =
                  Chart.overrides.doughnut.plugins.legend.labels.generateLabels(
                    chart,
                  );
                return base.map((item) => ({
                  ...item,
                  text:
                    mobile && item.text.length > 42
                      ? `${item.text.slice(0, 41)}…`
                      : item.text,
                }));
              },
            },
          },
          tooltip: {
            enabled: true,
            displayColors: true,
            boxWidth: 10,
            boxHeight: 10,
            padding: 10,
            bodySpacing: 4,
            callbacks: {
              title: (items) => {
                const idx = items[0]?.dataIndex ?? -1;
                const fullLabel = idx >= 0 ? categoryLabels[idx] || "" : "";
                return wrapLabel(fullLabel, 34);
              },
              label: (context) => {
                const total = context.dataset.data.reduce(
                  (sum, value) => sum + value,
                  0,
                );
                const value = Number(context.parsed) || 0;
                const percentage = total
                  ? ((value / total) * 100).toFixed(1)
                  : "0.0";
                return ` ${value} (${percentage}%)`;
              },
            },
          },
        },
      },
    });
  };

  renderCompanyChart();
  renderCategoryChart();

  let resizeTimer = null;
  const handleResize = () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      renderCompanyChart();
      renderCategoryChart();
    }, 150);
  };

  if (typeof ResizeObserver !== "undefined" && dataElement.parentElement) {
    const observer = new ResizeObserver(handleResize);
    observer.observe(dataElement.parentElement);
  } else {
    window.addEventListener("resize", handleResize);
  }
});
