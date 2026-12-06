const readChartData = (id) => {
  const element = document.getElementById(id);
  return element ? JSON.parse(element.textContent) : [];
};

if (typeof Chart !== "undefined") {
  const currencyCode = readChartData("currency-code") || "USD";
  const labels = readChartData("chart-labels");
  const expenseValues = readChartData("expense-data").map(Number);
  const incomeValues = readChartData("income-data").map(Number);
  const savingsValues = readChartData("savings-data").map(Number);
  const expenseCategoryRows = readChartData("expense-category-data");
  const incomeCategoryRows = readChartData("income-category-data");
  const yearLabels = readChartData("year-chart-labels");
  const yearExpenses = readChartData("year-expense-data").map(Number);
  const yearIncomes = readChartData("year-income-data").map(Number);
  const palette = ["#2457d6", "#37a77a", "#f0a238", "#db5265", "#7556c8", "#3ba4b5"];
  const formatMoney = (value) => {
    try {
      return new Intl.NumberFormat(undefined, {
        style: "currency",
        currency: currencyCode,
      }).format(Number(value));
    } catch {
      return `${currencyCode} ${Number(value).toFixed(2)}`;
    }
  };
  const moneyOptions = {
    responsive: true,
    plugins: {
      tooltip: {
        callbacks: {
          label: (context) => `${context.dataset.label || context.label}: ${formatMoney(context.parsed.y ?? context.parsed)}`,
        },
      },
    },
    scales: {
      y: { ticks: { callback: (value) => formatMoney(value) } },
    },
  };

  const createChart = (id, type, data, options = {}) => {
    const canvas = document.getElementById(id);
    if (canvas) new Chart(canvas, { type, data, options });
  };

  createChart("monthlyComparison", "bar", {
    labels,
    datasets: [
      { label: "Income", data: incomeValues, backgroundColor: "#37a77a" },
      { label: "Expenses", data: expenseValues, backgroundColor: "#db5265" },
    ],
  }, { ...moneyOptions, maintainAspectRatio: true });

  createChart("expenseBreakdown", "doughnut", {
    labels: expenseCategoryRows.map((row) => row["category__name"] || "Uncategorized"),
    datasets: [{
      data: expenseCategoryRows.map((row) => Number(row.total)),
      backgroundColor: palette,
    }],
  }, {
    responsive: true,
    plugins: {
      tooltip: {
        callbacks: {
          label: (context) => `${context.label}: ${formatMoney(context.parsed)}`,
        },
      },
    },
  });

  createChart("incomeBreakdown", "pie", {
    labels: incomeCategoryRows.map((row) => row["category__name"] || "Uncategorized"),
    datasets: [{
      data: incomeCategoryRows.map((row) => Number(row.total)),
      backgroundColor: palette,
    }],
  }, {
    responsive: true,
    plugins: {
      tooltip: {
        callbacks: {
          label: (context) => `${context.label}: ${formatMoney(context.parsed)}`,
        },
      },
    },
  });

  createChart("monthlySavings", "line", {
    labels,
    datasets: [{
      label: "Savings",
      data: savingsValues,
      borderColor: "#2457d6",
      backgroundColor: "rgba(36, 87, 214, 0.15)",
      fill: true,
      tension: 0.25,
    }],
  }, moneyOptions);

  createChart("monthlyExpenseTrend", "line", {
    labels,
    datasets: [{
      label: "Expenses",
      data: expenseValues,
      borderColor: "#db5265",
      backgroundColor: "rgba(219, 82, 101, 0.12)",
      fill: true,
      tension: 0.25,
    }],
  }, moneyOptions);

  createChart("yearlyOverview", "bar", {
    labels: yearLabels,
    datasets: [
      { label: "Income", data: yearIncomes, backgroundColor: "#37a77a" },
      { label: "Expenses", data: yearExpenses, backgroundColor: "#db5265" },
    ],
  }, moneyOptions);
}
