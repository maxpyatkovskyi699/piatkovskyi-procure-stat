document.addEventListener("DOMContentLoaded", () => {
  const dataElement = document.getElementById("analytics-chart-data");

  if (!dataElement || typeof Chart === "undefined") {
    return;
  }

  const companyLabels = JSON.parse(dataElement.dataset.companyLabels);
  const companyValues = JSON.parse(dataElement.dataset.companyValues);

  const categoryLabels = JSON.parse(dataElement.dataset.categoryLabels);
  const categoryValues = JSON.parse(dataElement.dataset.categoryValues);

  const companyCanvas = document.getElementById("companyChart");

  if (companyCanvas && companyLabels.length > 0) {
    new Chart(companyCanvas, {
      type: "bar",
      data: {
        labels: companyLabels,
        datasets: [
          {
            label: "Procurements",
            data: companyValues,
            backgroundColor: "rgba(59, 130, 246, 0.75)",
            borderColor: "rgba(59, 130, 246, 1)",
            borderWidth: 1,
            borderRadius: 6,
            barThickness: 22,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: false,
          },
          tooltip: {
            callbacks: {
              label: (context) => ` ${context.parsed.x} procurements`,
            },
          },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: {
              precision: 0,
            },
            grid: {
              color: "rgba(148, 163, 184, 0.15)",
            },
          },
          y: {
            grid: {
              display: false,
            },
          },
        },
      },
    });
  }

  const categoryCanvas = document.getElementById("categoryChart");

  if (categoryCanvas && categoryLabels.length > 0) {
    new Chart(categoryCanvas, {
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
            hoverOffset: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "65%",
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              usePointStyle: true,
              pointStyle: "circle",
              padding: 16,
            },
          },
          tooltip: {
            callbacks: {
              label: (context) => {
                const total = context.dataset.data.reduce((sum, value) => sum + value, 0);

                const value = context.parsed;
                const percentage = total ? ((value / total) * 100).toFixed(1) : 0;

                return ` ${context.label}: ${value} (${percentage}%)`;
              },
            },
          },
        },
      },
    });
  }
});
