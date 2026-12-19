/* PulseLens AI — Frontend State, API Client & Chart.js Studio */

(() => {
  "use strict";

  const PALETTE = {
    cyan: "#22d3ee",
    teal: "#2dd4bf",
    emerald: "#10b981",
    emeraldSoft: "#34d399",
    sky: "#38bdf8",
    indigo: "#818cf8",
    violet: "#8b5cf6",
    violetSoft: "#a78bfa",
    amber: "#f59e0b",
    amberSoft: "#fcd34d",
    rose: "#f43f5e",
    roseSoft: "#fb7185",
    pink: "#ec4899",
    slate: "#94a3b8",
    muted: "#64748b",
    grid: "rgba(148, 163, 184, 0.06)",
    cardBg: "rgba(11, 17, 32, 0.92)",
  };

  function makeGrad(ctx, colorTop, colorBottom, height = 260) {
    const g = ctx.createLinearGradient(0, 0, 0, height);
    g.addColorStop(0, colorTop);
    g.addColorStop(1, colorBottom);
    return g;
  }

  function makeDiagGrad(ctx, c1, c2) {
    const g = ctx.createLinearGradient(0, 0, 260, 260);
    g.addColorStop(0, c1);
    g.addColorStop(1, c2);
    return g;
  }

  function alpha(hex, a) {
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${a})`;
  }

  function weekBucket(dateStr) {
    const clean = (dateStr || "").slice(0, 10);
    const dt = new Date(`${clean}T00:00:00`);
    if (Number.isNaN(dt.getTime())) return "Unknown";
    const start = new Date(dt);
    start.setDate(dt.getDate() - dt.getDay() + (dt.getDay() === 0 ? -6 : 1));
    const mon = start.toLocaleString("en-US", { month: "short" });
    return `${mon} ${start.getDate()}`;
  }

  const PRESETS = {
    pos: {
      text: "Absolutely love these headphones! Sound clarity is incredible, battery lasts 3 days, and shipping arrived early.",
      rating: "5",
      product: "Aura ANC Headphones",
    },
    neu: {
      text: "The desk lamp looks decent for the price and arrived on time, though the brightness settings feel slightly limited.",
      rating: "3",
      product: "LumaDesk Pro",
    },
    neg: {
      text: "Delivery was delayed by 6 days and the box arrived crushed. Support ignored my ticket twice—really frustrating!",
      rating: "1",
      product: "BrewCraft Drip",
    },
  };

  const TABLE_PAGE_SIZE = 100;

  const state = {
    dashboard: null,
    activeFilter: "All",
    searchQuery: "",
    visibleRows: TABLE_PAGE_SIZE,
    charts: {},
    mode: { mode: "offline", provider: "gemini", model: "gemini-2.0-flash", note: "" },
  };

  function setLoading(isLoading, title = "Analyzing reviews...", sub = "Parsing file, scoring sentiment & building charts. Please wait.") {
    const overlay = $("loadingOverlay");
    if (!overlay) return;
    $("loadingTitle").textContent = title;
    $("loadingSub").textContent = sub;
    overlay.classList.toggle("hidden", !isLoading);
    $("navUploadBtn").disabled = isLoading;
    $("btnHeroUpload").disabled = isLoading;
  }

  const $ = (id) => document.getElementById(id);

  function showToast(msg, isError = false) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.toggle("error", isError);
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 3400);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function destroyChart(key) {
    if (state.charts[key]) {
      state.charts[key].destroy();
      delete state.charts[key];
    }
  }

  function computeFilteredCharts(reviews) {
    const split = { Positive: 0, Neutral: 0, Negative: 0 };
    const byDate = {};
    const byIssue = {};
    const emoOrder = ["Joy", "Trust", "Neutral", "Disappointment", "Frustration", "Anger"];
    const emoMap = Object.fromEntries(emoOrder.map((e) => [e, 0]));
    const byRating = {};
    const bins = [0, 0, 0, 0, 0];

    reviews.forEach((r) => {
      split[r.sentiment] = (split[r.sentiment] || 0) + 1;

      const dKey = (r.date || "Unknown").slice(0, 10);
      byDate[dKey] = byDate[dKey] || { Positive: 0, Neutral: 0, Negative: 0 };
      byDate[dKey][r.sentiment] += 1;

      byIssue[r.issue_category] = byIssue[r.issue_category] || { Positive: 0, Neutral: 0, Negative: 0 };
      byIssue[r.issue_category][r.sentiment] += 1;

      if (r.emotion in emoMap) emoMap[r.emotion] += 1;

      const rKey = r.rating ? `${r.rating}★` : "Unrated";
      byRating[rKey] = byRating[rKey] || { Positive: 0, Neutral: 0, Negative: 0 };
      byRating[rKey][r.sentiment] += 1;

      const pct = (r.confidence || 0) * 100;
      if (pct < 55) bins[0] += 1;
      else if (pct < 70) bins[1] += 1;
      else if (pct < 80) bins[2] += 1;
      else if (pct < 90) bins[3] += 1;
      else bins[4] += 1;
    });

    let dateKeys = Object.keys(byDate).sort();
    let trendLabels = dateKeys;
    let trendMap = byDate;

    // Group into clean weekly buckets when there are too many individual dates
    if (dateKeys.length > 10) {
      const byWeek = {};
      reviews.forEach((r) => {
        const iso = (r.date || "").slice(0, 10);
        const dt = new Date(`${iso}T00:00:00`);
        if (Number.isNaN(dt.getTime())) return;
        const start = new Date(dt);
        start.setDate(dt.getDate() - dt.getDay() + (dt.getDay() === 0 ? -6 : 1));
        const sortKey = start.toISOString().slice(0, 10);
        if (!byWeek[sortKey]) {
          byWeek[sortKey] = { label: weekBucket(iso), Positive: 0, Neutral: 0, Negative: 0 };
        }
        byWeek[sortKey][r.sentiment] += 1;
      });
      const wkKeys = Object.keys(byWeek).sort();
      trendLabels = wkKeys.map((k) => byWeek[k].label);
      trendMap = {};
      wkKeys.forEach((k) => {
        trendMap[byWeek[k].label] = byWeek[k];
      });
    } else {
      trendLabels = dateKeys.map((d) => {
        const dt = new Date(`${d}T00:00:00`);
        return Number.isNaN(dt.getTime())
          ? d
          : dt.toLocaleString("en-US", { month: "short", day: "numeric" });
      });
      trendMap = {};
      dateKeys.forEach((k, i) => {
        trendMap[trendLabels[i]] = byDate[k];
      });
    }

    const issueLabels = Object.keys(byIssue).sort((a, b) => {
      const sumA = byIssue[a].Positive + byIssue[a].Neutral + byIssue[a].Negative;
      const sumB = byIssue[b].Positive + byIssue[b].Neutral + byIssue[b].Negative;
      return sumB - sumA;
    });

    const ratingLabels = ["1★", "2★", "3★", "4★", "5★", "Unrated"].filter((k) => k in byRating);

    return {
      split,
      trend: {
        labels: trendLabels,
        positive: trendLabels.map((d) => trendMap[d].Positive),
        neutral: trendLabels.map((d) => trendMap[d].Neutral),
        negative: trendLabels.map((d) => trendMap[d].Negative),
      },
      issues: {
        labels: issueLabels,
        positive: issueLabels.map((i) => byIssue[i].Positive),
        neutral: issueLabels.map((i) => byIssue[i].Neutral),
        negative: issueLabels.map((i) => byIssue[i].Negative),
      },
      emotions: emoMap,
      ratings: {
        labels: ratingLabels.length ? ratingLabels : ["1★", "2★", "3★", "4★", "5★"],
        positive: ratingLabels.map((k) => byRating[k]?.Positive || 0),
        neutral: ratingLabels.map((k) => byRating[k]?.Neutral || 0),
        negative: ratingLabels.map((k) => byRating[k]?.Negative || 0),
      },
      histogram: {
        labels: ["40–55%", "55–70%", "70–80%", "80–90%", "90–100%"],
        counts: bins,
      },
    };
  }

  function renderCharts(filteredReviews) {
    if (typeof Chart === "undefined") return;
    const allReviews = state.dashboard ? state.dashboard.reviews : filteredReviews;
    const active = state.activeFilter;

    Chart.defaults.color = PALETTE.slate;
    Chart.defaults.font.family = '"Inter", system-ui, sans-serif';
    Chart.defaults.plugins.legend.labels.boxWidth = 10;
    Chart.defaults.plugins.legend.labels.boxHeight = 10;
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.tooltip.backgroundColor = "rgba(9, 13, 26, 0.94)";
    Chart.defaults.plugins.tooltip.borderColor = "rgba(148, 163, 184, 0.25)";
    Chart.defaults.plugins.tooltip.borderWidth = 1;
    Chart.defaults.plugins.tooltip.padding = 11;
    Chart.defaults.plugins.tooltip.cornerRadius = 10;

    // When backend aggregated a huge file (e.g. 500k rows), use the TRUE full-dataset chart totals!
    const isTruncated = state.dashboard && state.dashboard.preview_truncated && state.dashboard.charts;
    const serverCharts = isTruncated ? state.dashboard.charts : null;

    const full = serverCharts
      ? {
          split: serverCharts.sentiment_split,
          trend: serverCharts.sentiment_trend,
          issues: serverCharts.issue_categories,
          emotions: serverCharts.emotion_distribution,
          ratings: serverCharts.rating_vs_sentiment,
          histogram: serverCharts.confidence_histogram,
        }
      : computeFilteredCharts(allReviews);
    const data = serverCharts && active === "All" ? full : computeFilteredCharts(filteredReviews);
    const totalCountForDonut = isTruncated ? state.dashboard.kpis.total_reviews : allReviews.length;

    const commonScales = {
      x: {
        grid: { display: false },
        ticks: { color: "#94a3b8", font: { size: 11, weight: 500 }, padding: 6 },
        border: { display: false },
      },
      y: {
        beginAtZero: true,
        grace: "14%",
        grid: { color: PALETTE.grid, tickLength: 0 },
        ticks: { color: "#64748b", precision: 0, font: { size: 11 }, padding: 8 },
        border: { display: false },
      },
    };

    const dim = (sent) => (active === "All" || active === sent ? 1 : 0.16);

    // Soft neon stroke glow plugin for line chart
    const lineGlowPlugin = {
      id: "lineGlow",
      beforeDatasetsDraw(chart) {
        const { ctx } = chart;
        ctx.save();
        ctx.shadowBlur = 12;
        ctx.shadowOffsetY = 4;
      },
      beforeDatasetDraw(chart, args) {
        const ds = chart.data.datasets[args.index];
        chart.ctx.shadowColor = ds && ds.borderColor ? ds.borderColor : "transparent";
      },
      afterDatasetsDraw(chart) {
        chart.ctx.restore();
      },
    };

    // Center label plugin for Donut
    const donutCenterPlugin = {
      id: "donutCenter",
      afterDraw(chart) {
        const { ctx, chartArea } = chart;
        if (!chartArea) return;
        const cx = (chartArea.left + chartArea.right) / 2;
        const cy = (chartArea.top + chartArea.bottom) / 2;
        const total = totalCountForDonut;
        const count = active === "All" ? total : (full.split[active] || 0);
        const pct = total ? Math.round((count / total) * 100) : 0;
        const label = active === "All" ? "Total Reviews" : `${active} · ${pct}%`;

        ctx.save();
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = "#f8fafc";
        ctx.font = total >= 100000 ? '700 22px "Space Grotesk", "Inter", sans-serif' : '700 32px "Space Grotesk", "Inter", sans-serif';
        ctx.fillText(count.toLocaleString(), cx, cy - 8);
        ctx.fillStyle = "#94a3b8";
        ctx.font = '500 11px "Inter", sans-serif';
        ctx.fillText(label, cx, cy + 18);
        ctx.restore();
      },
    };

    // 1. Sentiment Split Donut (floating rounded gradient arcs, zero harsh ink borders)
    destroyChart("split");
    const splitCtx = $("chartSplit").getContext("2d");
    const splitTotal = Math.max(1, full.split.Positive + full.split.Neutral + full.split.Negative);
    const pctLabel = (name, val) => `${name} ${Math.round((val / splitTotal) * 100)}%`;

    state.charts.split = new Chart(splitCtx, {
      type: "doughnut",
      data: {
        labels: [
          pctLabel("Positive", full.split.Positive),
          pctLabel("Neutral", full.split.Neutral),
          pctLabel("Negative", full.split.Negative),
        ],
        datasets: [
          {
            data: [full.split.Positive, full.split.Neutral, full.split.Negative],
            backgroundColor: [
              makeDiagGrad(
                splitCtx,
                alpha(PALETTE.teal, active === "All" || active === "Positive" ? 0.95 : 0.16),
                alpha(PALETTE.emerald, active === "All" || active === "Positive" ? 0.85 : 0.14),
              ),
              makeDiagGrad(
                splitCtx,
                alpha(PALETTE.amberSoft, active === "All" || active === "Neutral" ? 0.92 : 0.16),
                alpha(PALETTE.amber, active === "All" || active === "Neutral" ? 0.82 : 0.14),
              ),
              makeDiagGrad(
                splitCtx,
                alpha(PALETTE.roseSoft, active === "All" || active === "Negative" ? 0.95 : 0.16),
                alpha(PALETTE.pink, active === "All" || active === "Negative" ? 0.84 : 0.14),
              ),
            ],
            hoverBackgroundColor: [PALETTE.teal, PALETTE.amberSoft, PALETTE.roseSoft],
            borderWidth: 0,
            borderRadius: 10,
            spacing: 4,
            offset: [
              active === "Positive" ? 9 : 0,
              active === "Neutral" ? 9 : 0,
              active === "Negative" ? 9 : 0,
            ],
            hoverOffset: 7,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "74%",
        layout: { padding: 6 },
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              padding: 14,
              color: "#cbd5e1",
              font: { size: 11, weight: 500 },
            },
          },
          tooltip: {
            callbacks: {
              label: (ctx) => ` ${ctx.parsed.toLocaleString()} reviews`,
            },
          },
        },
      },
      plugins: [donutCenterPlugin],
    });

    // 2. Sentiment Trend Line (monotone smooth curves — zero dip below 0, soft neon glow)
    destroyChart("trend");
    const trendCtx = $("chartTrend").getContext("2d");
    state.charts.trend = new Chart(trendCtx, {
      type: "line",
      data: {
        labels: full.trend.labels,
        datasets: [
          {
            label: "Positive",
            data: full.trend.positive,
            borderColor: alpha(PALETTE.teal, dim("Positive")),
            backgroundColor: makeGrad(trendCtx, alpha(PALETTE.teal, dim("Positive") * 0.22), alpha(PALETTE.teal, 0.0)),
            borderWidth: active === "Positive" ? 3 : 2.4,
            pointRadius: 0,
            pointHoverRadius: 6,
            pointHoverBackgroundColor: PALETTE.teal,
            pointHoverBorderColor: "#ffffff",
            pointHoverBorderWidth: 2,
            cubicInterpolationMode: "monotone",
            tension: 0.35,
            fill: active === "All" || active === "Positive",
          },
          {
            label: "Neutral",
            data: full.trend.neutral,
            borderColor: alpha(PALETTE.amberSoft, dim("Neutral")),
            backgroundColor: makeGrad(trendCtx, alpha(PALETTE.amber, dim("Neutral") * 0.18), alpha(PALETTE.amber, 0.0)),
            borderWidth: active === "Neutral" ? 3 : 2.1,
            pointRadius: 0,
            pointHoverRadius: 6,
            pointHoverBackgroundColor: PALETTE.amberSoft,
            pointHoverBorderColor: "#ffffff",
            pointHoverBorderWidth: 2,
            cubicInterpolationMode: "monotone",
            tension: 0.35,
            fill: active === "Neutral",
          },
          {
            label: "Negative",
            data: full.trend.negative,
            borderColor: alpha(PALETTE.roseSoft, dim("Negative")),
            backgroundColor: makeGrad(trendCtx, alpha(PALETTE.pink, dim("Negative") * 0.2), alpha(PALETTE.rose, 0.0)),
            borderWidth: active === "Negative" ? 3 : 2.4,
            pointRadius: 0,
            pointHoverRadius: 6,
            pointHoverBackgroundColor: PALETTE.roseSoft,
            pointHoverBorderColor: "#ffffff",
            pointHoverBorderWidth: 2,
            cubicInterpolationMode: "monotone",
            tension: 0.35,
            fill: active === "All" || active === "Negative",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: { top: 4, right: 8, left: 2 } },
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top", align: "end", labels: { color: "#cbd5e1", padding: 14, font: { size: 11, weight: 500 } } },
        },
        scales: commonScales,
      },
      plugins: [lineGlowPlugin],
    });

    // 3. Issue Categories Stacked Bar (clean bento pill segments with card-matched gaps)
    destroyChart("issues");
    const issueCtx = $("chartIssues").getContext("2d");
    state.charts.issues = new Chart(issueCtx, {
      type: "bar",
      data: {
        labels: full.issues.labels,
        datasets: [
          {
            label: "Positive",
            data: full.issues.positive,
            backgroundColor: makeGrad(issueCtx, alpha(PALETTE.teal, dim("Positive") * 0.92), alpha(PALETTE.emerald, dim("Positive") * 0.7)),
            borderColor: PALETTE.cardBg,
            borderWidth: 2,
            borderSkipped: false,
            borderRadius: 6,
            maxBarThickness: 40,
          },
          {
            label: "Neutral",
            data: full.issues.neutral,
            backgroundColor: makeGrad(issueCtx, alpha(PALETTE.amberSoft, dim("Neutral") * 0.9), alpha(PALETTE.amber, dim("Neutral") * 0.72)),
            borderColor: PALETTE.cardBg,
            borderWidth: 2,
            borderSkipped: false,
            borderRadius: 6,
            maxBarThickness: 40,
          },
          {
            label: "Negative",
            data: full.issues.negative,
            backgroundColor: makeGrad(issueCtx, alpha(PALETTE.roseSoft, dim("Negative") * 0.92), alpha(PALETTE.pink, dim("Negative") * 0.72)),
            borderColor: PALETTE.cardBg,
            borderWidth: 2,
            borderSkipped: false,
            borderRadius: 6,
            maxBarThickness: 40,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "top", align: "end", labels: { color: "#cbd5e1", padding: 14, font: { size: 11, weight: 500 } } } },
        scales: {
          x: { stacked: true, grid: { display: false }, ticks: { color: "#94a3b8", font: { size: 11, weight: 500 }, padding: 6 }, border: { display: false } },
          y: { stacked: true, beginAtZero: true, grace: "12%", grid: { color: PALETTE.grid }, ticks: { color: "#64748b", precision: 0, font: { size: 11 }, padding: 8 }, border: { display: false } },
        },
      },
    });

    // 4. Emotion Distribution Bar (vertical Aurora spectrum gradients)
    destroyChart("emotion");
    const emoCtx = $("chartEmotion").getContext("2d");
    const emoLabels = Object.keys(data.emotions);
    const emoColors = [
      makeGrad(emoCtx, alpha(PALETTE.teal, 0.92), alpha(PALETTE.emerald, 0.35)),
      makeGrad(emoCtx, alpha(PALETTE.sky, 0.92), alpha(PALETTE.cyan, 0.3)),
      makeGrad(emoCtx, alpha(PALETTE.indigo, 0.85), alpha(PALETTE.slate, 0.25)),
      makeGrad(emoCtx, alpha(PALETTE.amberSoft, 0.9), alpha(PALETTE.amber, 0.3)),
      makeGrad(emoCtx, alpha(PALETTE.violetSoft, 0.92), alpha(PALETTE.violet, 0.32)),
      makeGrad(emoCtx, alpha(PALETTE.roseSoft, 0.92), alpha(PALETTE.pink, 0.32)),
    ];
    state.charts.emotion = new Chart(emoCtx, {
      type: "bar",
      data: {
        labels: emoLabels,
        datasets: [
          {
            label: "Reviews",
            data: emoLabels.map((k) => data.emotions[k]),
            backgroundColor: emoColors,
            borderRadius: { topLeft: 8, topRight: 8, bottomLeft: 2, bottomRight: 2 },
            borderSkipped: false,
            maxBarThickness: 34,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: commonScales,
      },
    });

    // 5. Rating vs Sentiment Grouped Bar (soft aurora gradients)
    destroyChart("rating");
    const ratCtx = $("chartRating").getContext("2d");
    state.charts.rating = new Chart(ratCtx, {
      type: "bar",
      data: {
        labels: full.ratings.labels,
        datasets: [
          { label: "Positive", data: full.ratings.positive, backgroundColor: makeGrad(ratCtx, alpha(PALETTE.teal, dim("Positive") * 0.9), alpha(PALETTE.emerald, dim("Positive") * 0.42)), borderRadius: { topLeft: 6, topRight: 6 }, maxBarThickness: 20 },
          { label: "Neutral", data: full.ratings.neutral, backgroundColor: makeGrad(ratCtx, alpha(PALETTE.amberSoft, dim("Neutral") * 0.9), alpha(PALETTE.amber, dim("Neutral") * 0.4)), borderRadius: { topLeft: 6, topRight: 6 }, maxBarThickness: 20 },
          { label: "Negative", data: full.ratings.negative, backgroundColor: makeGrad(ratCtx, alpha(PALETTE.roseSoft, dim("Negative") * 0.9), alpha(PALETTE.pink, dim("Negative") * 0.42)), borderRadius: { topLeft: 6, topRight: 6 }, maxBarThickness: 20 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "top", align: "end", labels: { color: "#cbd5e1", font: { size: 11, weight: 500 } } } },
        scales: commonScales,
      },
    });

    // 6. Confidence Histogram (Violet -> Cyan aurora vertical gradient)
    destroyChart("confidence");
    const confCtx = $("chartConfidence").getContext("2d");
    state.charts.confidence = new Chart(confCtx, {
      type: "bar",
      data: {
        labels: data.histogram.labels,
        datasets: [
          {
            label: "Reviews",
            data: data.histogram.counts,
            backgroundColor: makeGrad(confCtx, "rgba(167, 139, 250, 0.92)", "rgba(34, 211, 238, 0.25)"),
            borderRadius: { topLeft: 8, topRight: 8, bottomLeft: 2, bottomRight: 2 },
            borderSkipped: false,
            maxBarThickness: 38,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: commonScales,
      },
    });
  }

  function getFilteredReviews() {
    if (!state.dashboard) return [];
    const q = state.searchQuery.trim().toLowerCase();
    return state.dashboard.reviews.filter((r) => {
      if (state.activeFilter !== "All" && r.sentiment !== state.activeFilter) return false;
      if (!q) return true;
      return (
        r.text.toLowerCase().includes(q) ||
        r.product.toLowerCase().includes(q) ||
        r.issue_category.toLowerCase().includes(q) ||
        r.emotion.toLowerCase().includes(q)
      );
    });
  }

  function renderTable(reviews) {
    const tbody = $("reviewsTableBody");
    const loadMoreBtn = $("loadMoreBtn");
    if (!reviews.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:#94a3b8;padding:24px;">No reviews match the current filter.</td></tr>';
      $("tableCount").textContent = "Showing 0 reviews";
      loadMoreBtn.classList.add("hidden");
      return;
    }
    const slice = reviews.slice(0, state.visibleRows);
    tbody.innerHTML = slice
      .map((r) => {
        const sentClass = `badge-${r.sentiment.toLowerCase()}`;
        const stars = r.rating ? `${r.rating}★` : "—";
        return `
          <tr>
            <td style="white-space:nowrap;color:#94a3b8;">${escapeHtml(r.date)}</td>
            <td style="font-weight:600;white-space:nowrap;">${escapeHtml(r.product)}</td>
            <td class="review-cell-text">
              <div>${escapeHtml(r.text)}</div>
              <div class="reply-preview"><strong>AI Reply:</strong> ${escapeHtml(r.suggested_reply)}</div>
            </td>
            <td style="white-space:nowrap;">${stars}</td>
            <td><span class="badge ${sentClass}">${escapeHtml(r.sentiment)}</span></td>
            <td>${escapeHtml(r.emotion)}</td>
            <td style="white-space:nowrap;">${escapeHtml(r.issue_category)}</td>
            <td style="white-space:nowrap;color:#cbd5e1;">${Math.round(r.confidence * 100)}%</td>
          </tr>
        `;
      })
      .join("");
    const totalAll = state.dashboard.kpis.total_reviews || state.dashboard.reviews.length;
    const previewNote = state.dashboard.preview_truncated
      ? ` (previewing first ${state.dashboard.reviews.length.toLocaleString()} of ${totalAll.toLocaleString()} analyzed)`
      : ` (${totalAll.toLocaleString()} total)`;
    $("tableCount").textContent = `Showing ${slice.length} of ${reviews.length.toLocaleString()} matching reviews${previewNote}`;
    const remaining = reviews.length - slice.length;
    if (remaining > 0) {
      loadMoreBtn.textContent = `Load ${Math.min(TABLE_PAGE_SIZE, remaining)} more (${remaining} left)`;
      loadMoreBtn.classList.remove("hidden");
    } else {
      loadMoreBtn.classList.add("hidden");
    }
  }

  function renderDashboard(payload) {
    state.dashboard = payload;
    const { kpis, insights } = payload;

    $("datasetLabel").textContent = payload.filename || payload.source;
    $("engineLabel").textContent = payload.engine;
    $("lastUpdatedBadge").textContent = `${kpis.total_reviews.toLocaleString()} reviews analyzed`;

    const detBar = $("detectedColsBar");
    if (detBar && payload.detected_columns && Object.keys(payload.detected_columns).length) {
      const dc = payload.detected_columns;
      const sampleRow = payload.reviews && payload.reviews[0] ? payload.reviews[0].text.slice(0, 70) : "";
      detBar.innerHTML = `
        <span>Detected Columns:</span>
        <span class="detected-chip">Text: <strong>${escapeHtml(dc.text || "none")}</strong></span>
        <span class="detected-chip">Rating: <strong>${escapeHtml(dc.rating || "none")}</strong></span>
        <span class="detected-chip">Date: <strong>${escapeHtml(dc.date || "none")}</strong></span>
        <span class="detected-chip">Product: <strong>${escapeHtml(dc.product || "none")}</strong></span>
        ${sampleRow ? `<span class="detected-chip">Sample: <em>"${escapeHtml(sampleRow)}${payload.reviews[0].text.length > 70 ? "…" : ""}"</em></span>` : ""}
      `;
      detBar.classList.remove("hidden");
    } else if (detBar) {
      detBar.classList.add("hidden");
    }

    $("kpiTotal").textContent = kpis.total_reviews.toLocaleString();
    $("kpiTotalSub").textContent = kpis.avg_rating ? `Avg rating: ${kpis.avg_rating} / 5` : "No star rating column";
    $("kpiPositive").textContent = `${kpis.positive_rate}%`;
    $("kpiPositiveSub").textContent = `Neutral ${kpis.neutral_rate}% · Negative ${kpis.negative_rate}%`;
    $("kpiConfidence").textContent = `${kpis.avg_confidence}%`;
    $("kpiConfidenceSub").textContent = "Avg certainty across batch";
    $("kpiTopIssue").textContent = kpis.top_issue;
    $("kpiTopIssueSub").textContent = kpis.top_issue_count > 0
      ? `${kpis.top_issue_count} negative mention(s)`
      : "No negative drivers detected";

    $("execSummary").textContent = insights.executive_summary;

    $("barPos").style.width = `${kpis.positive_rate}%`;
    $("barNeu").style.width = `${kpis.neutral_rate}%`;
    $("barNeg").style.width = `${kpis.negative_rate}%`;
    $("sentBarLegend").innerHTML = `
      <span><i class="dot dot-pos"></i> Positive <strong>${kpis.positive_rate}%</strong></span>
      <span><i class="dot dot-neu"></i> Neutral <strong>${kpis.neutral_rate}%</strong></span>
      <span><i class="dot dot-neg"></i> Negative <strong>${kpis.negative_rate}%</strong></span>
    `;

    const engineBadge = $("engineBadge");
    if (engineBadge) {
      const isOnlineEngine = payload.engine && !payload.engine.startsWith("offline");
      engineBadge.textContent = isOnlineEngine ? "LLM Live" : "Zero-Key";
    }

    const hlMeta = [
      { cls: "hl-rose", icon: "⚠" },
      { cls: "hl-cyan", icon: "◉" },
      { cls: "hl-amber", icon: "⚑" },
    ];
    $("insightHighlights").innerHTML = insights.highlights
      .map((h, idx) => {
        const meta = hlMeta[idx % hlMeta.length];
        return `<li class="${meta.cls}"><span class="hl-icon" aria-hidden="true">${meta.icon}</span><span>${escapeHtml(h)}</span></li>`;
      })
      .join("");

    const queueEl = $("priorityQueue");
    if (!insights.priority_queue.length) {
      queueEl.innerHTML = '<div class="queue-item sev-low"><p class="queue-action">No negative issue clusters detected in this dataset.</p></div>';
    } else {
      queueEl.innerHTML = insights.priority_queue
        .map((item) => {
          const level = item.priority.toLowerCase();
          const pClass = `badge-${level}`;
          const barW = Math.min(100, Math.max(6, Math.round(item.share_pct)));
          return `
            <div class="queue-item sev-${level}">
              <div class="queue-item-head">
                <span class="queue-cat">${escapeHtml(item.category)}</span>
                <span class="badge ${pClass}">${escapeHtml(item.priority)}</span>
              </div>
              <p class="queue-action">${escapeHtml(item.recommended_action)}</p>
              <div class="queue-meter" title="${item.share_pct}% share of negative reviews">
                <div class="queue-meter-fill" style="width:${barW}%"></div>
              </div>
              <div class="queue-meta">${item.negative_count} neg / ${item.total_count} total · <strong>${item.share_pct}%</strong> of negative volume</div>
            </div>
          `;
        })
        .join("");
    }

    updateExportLink();
    refreshFilteredViews();
    populateReplyStudio();
  }

  function updateExportLink() {
    const link = $("exportCsvBtn");
    link.href = state.activeFilter === "All"
      ? "/api/export"
      : `/api/export?sentiment=${encodeURIComponent(state.activeFilter)}`;
  }

  function refreshFilteredViews() {
    const filtered = getFilteredReviews();
    renderCharts(filtered);
    renderTable(filtered);
  }

  async function loadDemoData() {
    const btn = $("btnTrySample");
    if (btn) btn.disabled = true;
    try {
      const res = await fetch("/api/demo");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderDashboard(data);
      showToast(`Loaded ${data.kpis.total_reviews} sample e-commerce reviews.`);
    } catch (err) {
      showToast(`Failed to load sample data: ${err.message}`, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleFileUpload(file) {
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    setLoading(true, `Analyzing "${file.name}"...`, "Detecting columns, scoring sentiment & building charts. Please wait.");
    try {
      const res = await fetch("/api/upload", { method: "POST", body: formData });
      const rawText = await res.text();
      let data = {};
      try {
        data = JSON.parse(rawText);
      } catch {
        throw new Error(res.ok ? "Unexpected response from server." : `Upload failed (${res.status}): ${rawText.slice(0, 120)}`);
      }
      if (!res.ok) throw new Error(data.detail || `Upload failed (${res.status})`);
      state.activeFilter = "All";
      state.visibleRows = TABLE_PAGE_SIZE;
      document.querySelectorAll(".filter-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.filter === "All");
      });
      renderDashboard(data);
      const colInfo = data.detected_columns?.text ? ` (text column: "${data.detected_columns.text}")` : "";
      showToast(`Analyzed ${data.kpis.total_reviews.toLocaleString()} rows from ${file.name}${colInfo}.`);
      $("dashboard").scrollIntoView({ behavior: "smooth" });
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
      $("fileInput").value = "";
    }
  }

  async function fetchMode() {
    try {
      const res = await fetch("/api/mode");
      if (!res.ok) return;
      state.mode = await res.json();
      syncModeUI();
    } catch {
      /* ignore transient */
    }
  }

  function syncModeUI() {
    const isOnline = state.mode.mode === "online";
    $("modeToggleBtn").classList.toggle("is-online", isOnline);
    $("modeLabel").textContent = isOnline
      ? `Online (${state.mode.provider})`
      : "Offline NLP";
    $("modeSelect").value = state.mode.mode;
    $("providerSelect").value = state.mode.provider;
    $("modeNote").textContent = state.mode.note || "";
  }

  async function saveMode() {
    const payload = {
      mode: $("modeSelect").value,
      provider: $("providerSelect").value,
    };
    try {
      const res = await fetch("/api/mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not update mode.");
      state.mode = data;
      syncModeUI();
      $("modeModal").classList.add("hidden");
      showToast(data.note);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderSingleResult(r) {
    const sentClass = `badge-${r.sentiment.toLowerCase()}`;
    const confPct = Math.round(r.confidence * 100);
    const kws = (r.keywords || []).map((k) => `<span class="kw-chip">${escapeHtml(k)}</span>`).join("");

    $("singleResult").innerHTML = `
      <div class="res-head">
        <span class="badge ${sentClass}" style="font-size:0.86rem;padding:5px 14px;">${escapeHtml(r.sentiment)}</span>
        <span style="font-size:0.76rem;color:#94a3b8;">Engine: ${escapeHtml(r.engine)}</span>
      </div>
      <div>
        <div style="display:flex;justify-content:space-between;font-size:0.82rem;">
          <span>Confidence Score</span>
          <strong>${confPct}%</strong>
        </div>
        <div class="meter"><div class="meter-fill" style="width:${confPct}%"></div></div>
      </div>
      <div class="res-grid">
        <div class="res-stat"><small>Polarity</small><strong>${r.score >= 0 ? "+" : ""}${r.score}</strong></div>
        <div class="res-stat"><small>Emotion</small><strong>${escapeHtml(r.emotion)}</strong></div>
        <div class="res-stat"><small>Issue Category</small><strong>${escapeHtml(r.issue_category)}</strong></div>
      </div>
      <div>
        <small style="color:#64748b;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.07em;">Extracted Keywords</small>
        <div class="kw-list" style="margin-top:6px;">${kws || '<span class="kw-chip">general</span>'}</div>
      </div>
      <div class="reply-box">
        <div class="reply-box-head">
          <span>AI Suggested Reply</span>
          <button type="button" class="copy-btn" id="copyReplyBtn">Copy</button>
        </div>
        <p style="margin:0;font-size:0.88rem;color:#e2e8f0;">${escapeHtml(r.suggested_reply)}</p>
      </div>
    `;

    const copyBtn = $("copyReplyBtn");
    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(r.suggested_reply);
          showToast("Suggested reply copied to clipboard.");
        } catch {
          showToast("Could not copy automatically.", true);
        }
      });
    }
  }

  async function submitSingleReview(event) {
    event.preventDefault();
    const text = $("singleText").value.trim();
    if (text.length < 2) return;
    const ratingVal = $("singleRating").value;
    const productVal = $("singleProduct").value.trim();

    $("analyzeBtn").disabled = true;
    $("analyzeBtn").textContent = "Analyzing...";
    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          rating: ratingVal ? Number(ratingVal) : null,
          product: productVal || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Analysis failed.");
      renderSingleResult(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      $("analyzeBtn").disabled = false;
      $("analyzeBtn").textContent = "Analyze Review";
    }
  }

  let activeTone = "empathetic";

  function answerCopilotQuery(rawQuery) {
    const q = rawQuery.trim().toLowerCase();
    const d = state.dashboard;
    if (!d) return "Please upload a CSV/Excel file or wait for sample data to finish loading first.";

    const { kpis, insights, reviews, charts } = d;
    const total = kpis.total_reviews.toLocaleString();

    if (q.includes("action") || q.includes("plan") || q.includes("fix") || q.includes("recommend") || q.includes("step")) {
      if (!insights.priority_queue.length) {
        return `Dataset health looks clean across ${total} reviews — no critical negative issue clusters detected. Focus on maintaining response speed and amplifying positive testimonials.`;
      }
      const steps = insights.priority_queue.slice(0, 3).map((item, i) =>
        `${i + 1}. [${item.priority}] ${item.category} (${item.negative_count.toLocaleString()} neg, ${item.share_pct}% share): ${item.recommended_action}`
      );
      return `Recommended 3-step action plan from ${total} analyzed reviews:\n\n${steps.join("\n")}`;
    }

    if (q.includes("product") || q.includes("worst") || q.includes("item") || q.includes("sku")) {
      const stats = {};
      reviews.forEach((r) => {
        const key = r.product || "Unknown";
        stats[key] = stats[key] || { total: 0, neg: 0, sum: 0 };
        stats[key].total += 1;
        stats[key].sum += r.score || 0;
        if (r.sentiment === "Negative") stats[key].neg += 1;
      });
      const ranked = Object.entries(stats)
        .filter(([, s]) => s.neg > 0)
        .sort((a, b) => b[1].neg - a[1].neg || a[1].sum / a[1].total - b[1].sum / b[1].total)
        .slice(0, 4);
      if (!ranked.length) {
        return `No negative product hotspots found in the previewed ${reviews.length.toLocaleString()} reviews.`;
      }
      const lines = ranked.map(([name, s], i) => `${i + 1}. ${name} — ${s.neg} negative / ${s.total} total (avg score ${(s.sum / s.total).toFixed(2)})`);
      return `Products needing the most attention (from ${reviews.length.toLocaleString()} previewed rows):\n\n${lines.join("\n")}`;
    }

    if (q.includes("love") || q.includes("positive") || q.includes("best") || q.includes("highlight") || q.includes("good")) {
      const posQuote = reviews.find((r) => r.sentiment === "Positive");
      const quoteLine = posQuote ? `\n\nSample praise (${posQuote.product}): "${posQuote.text.slice(0, 150)}"` : "";
      return `Positive sentiment stands at ${kpis.positive_rate}% across ${total} reviews` +
        (kpis.avg_rating ? ` (avg rating ${kpis.avg_rating}/5).` : ".") +
        quoteLine;
    }

    if (q.includes("emotion") || q.includes("confidence") || q.includes("tone")) {
      const emoEntries = Object.entries(charts.emotion_distribution || {})
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3)
        .map(([k, v]) => `${k} (${v.toLocaleString()})`);
      return `Average model confidence is ${kpis.avg_confidence}% across ${total} reviews.\nTop detected emotions: ${emoEntries.join(", ")}.`;
    }

    if (q.includes("complaint") || q.includes("negative") || q.includes("issue") || q.includes("top") || q.includes("problem") || q.includes("risk")) {
      if (!insights.priority_queue.length) {
        return `No recurring negative issue clusters were detected across ${total} reviews (Negative rate: ${kpis.negative_rate}%).`;
      }
      const lines = insights.priority_queue.slice(0, 4).map((it) =>
        `• ${it.category} [${it.priority}] — ${it.negative_count.toLocaleString()} negative (${it.share_pct}% share)`
      );
      const quote = insights.priority_queue[0].sample_quote
        ? `\n\nExample quote: "${insights.priority_queue[0].sample_quote}"`
        : "";
      return `Top dissatisfaction drivers across ${total} reviews (${kpis.negative_rate}% Negative):\n\n${lines.join("\n")}${quote}`;
    }

    return `${insights.executive_summary}\n\nTip: Try asking "Top complaints?", "Worst products?", "Action plan", or "Positive highlights".`;
  }

  function appendChatMsg(text, role = "ai") {
    const feed = $("copilotFeed");
    if (!feed) return;
    const div = document.createElement("div");
    div.className = `chat-msg chat-${role}`;
    if (role === "ai") {
      div.innerHTML = `<span class="chat-avatar">✦</span><div class="chat-bubble"><strong>PulseLens Copilot</strong><p>${escapeHtml(text)}</p></div>`;
    } else {
      div.innerHTML = `<div class="chat-bubble"><p>${escapeHtml(text)}</p></div>`;
    }
    feed.appendChild(div);
    feed.scrollTop = feed.scrollHeight;
  }

  function buildTonedReply(review, tone) {
    if (!review) return "Select a review to generate a tailored reply.";
    const prod = review.product && review.product !== "Uploaded Product" ? ` your ${review.product}` : " your recent order";
    const issue = review.issue_category;

    if (review.sentiment === "Positive") {
      if (tone === "executive") return `Thank you for sharing your positive experience with${prod}. Feedback like yours reinforces our quality standards, and we look forward to serving you again.`;
      if (tone === "recovery") return `We're thrilled you loved${prod}! As a thank-you for the kind review, use code THANKYOU10 for 10% off your next order.`;
      if (tone === "concise") return `Thanks so much for the awesome feedback on${prod}! Glad you loved it.`;
      return `This truly made our day — thank you for loving${prod}! We're grateful for your support and can't wait to delight you again.`;
    }

    if (tone === "executive") {
      return `Thank you for bringing this ${issue.toLowerCase()} matter regarding${prod} to our attention. We have logged this with our operations lead and will prioritize a prompt resolution. Please reply with your order ID so we can follow up directly.`;
    }
    if (tone === "recovery") {
      return `We're truly sorry about the ${issue.toLowerCase()} issue with${prod}. We'd love to make it right immediately with a replacement or full refund, plus a 20% goodwill credit on us. Please share your order number and we'll handle it today.`;
    }
    if (tone === "concise") {
      return `Sorry about the ${issue.toLowerCase()} experience with${prod}. Please share your order ID — we'll fix this right away.`;
    }
    return review.suggested_reply;
  }

  function populateReplyStudio() {
    const sel = $("replyReviewSelect");
    if (!sel || !state.dashboard) return;
    const prioritized = [
      ...state.dashboard.reviews.filter((r) => r.sentiment === "Negative"),
      ...state.dashboard.reviews.filter((r) => r.sentiment === "Neutral"),
      ...state.dashboard.reviews.filter((r) => r.sentiment === "Positive"),
    ].slice(0, 40);

    sel.innerHTML = prioritized
      .map((r) => {
        const snippet = r.text.length > 56 ? `${r.text.slice(0, 53)}…` : r.text;
        return `<option value="${r.id}">[${r.sentiment}] ${escapeHtml(r.product)} — ${escapeHtml(snippet)}</option>`;
      })
      .join("");
    renderStudioReply();
  }

  function renderStudioReply() {
    const sel = $("replyReviewSelect");
    if (!sel || !state.dashboard) return;
    const id = Number(sel.value);
    const review = state.dashboard.reviews.find((r) => r.id === id) || state.dashboard.reviews[0];
    if (!review) return;
    $("selectedQuoteBox").innerHTML = `<small>${escapeHtml(review.sentiment)} · ${escapeHtml(review.product)} · ${escapeHtml(review.issue_category)}</small><p>"${escapeHtml(review.text)}"</p>`;
    $("studioReplyText").textContent = buildTonedReply(review, activeTone);
    $("studioReplyMeta").textContent = `Tone: ${activeTone} · Detected emotion: ${review.emotion} · Confidence: ${Math.round(review.confidence * 100)}%`;
  }

  function wireEvents() {
    const trySampleBtn = $("btnTrySample");
    if (trySampleBtn) trySampleBtn.addEventListener("click", loadDemoData);
    $("navUploadBtn").addEventListener("click", () => $("fileInput").click());
    $("btnHeroUpload").addEventListener("click", () => $("fileInput").click());
    $("fileInput").addEventListener("change", (e) => handleFileUpload(e.target.files[0]));

    // Lab tab switching
    document.querySelectorAll(".lab-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.labTab;
        document.querySelectorAll(".lab-tab").forEach((t) => t.classList.toggle("active", t === tab));
        ["copilot", "reply", "single"].forEach((name) => {
          const panel = $(`lab-${name}`);
          if (panel) panel.classList.toggle("hidden", name !== target);
        });
      });
    });

    // AI Copilot form & quick prompt chips
    const copilotForm = $("copilotForm");
    if (copilotForm) {
      copilotForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const input = $("copilotInput");
        const q = input.value.trim();
        if (!q) return;
        appendChatMsg(q, "user");
        input.value = "";
        setTimeout(() => appendChatMsg(answerCopilotQuery(q), "ai"), 160);
      });
    }
    document.querySelectorAll(".prompt-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const q = chip.dataset.ask;
        appendChatMsg(q, "user");
        setTimeout(() => appendChatMsg(answerCopilotQuery(q), "ai"), 160);
      });
    });

    // Reply Studio
    const replySel = $("replyReviewSelect");
    if (replySel) replySel.addEventListener("change", renderStudioReply);
    document.querySelectorAll(".tone-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTone = btn.dataset.tone;
        document.querySelectorAll(".tone-pill").forEach((b) => b.classList.toggle("active", b === btn));
        renderStudioReply();
      });
    });
    const copyStudioBtn = $("copyStudioReplyBtn");
    if (copyStudioBtn) {
      copyStudioBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText($("studioReplyText").textContent);
          showToast("Draft reply copied to clipboard.");
        } catch {
          showToast("Could not copy automatically.", true);
        }
      });
    }

    $("modeToggleBtn").addEventListener("click", () => {
      syncModeUI();
      $("modeModal").classList.remove("hidden");
    });
    $("closeModeModal").addEventListener("click", () => $("modeModal").classList.add("hidden"));
    $("cancelModeBtn").addEventListener("click", () => $("modeModal").classList.add("hidden"));
    $("saveModeBtn").addEventListener("click", saveMode);

    document.querySelectorAll(".filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeFilter = btn.dataset.filter;
        document.querySelectorAll(".filter-pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        updateExportLink();
        refreshFilteredViews();
      });
    });

    $("searchInput").addEventListener("input", (e) => {
      state.searchQuery = e.target.value;
      state.visibleRows = TABLE_PAGE_SIZE;
      refreshFilteredViews();
    });

    $("loadMoreBtn").addEventListener("click", () => {
      state.visibleRows += TABLE_PAGE_SIZE;
      renderTable(getFilteredReviews());
    });

    document.querySelectorAll(".preset-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = PRESETS[btn.dataset.preset];
        if (!p) return;
        $("singleText").value = p.text;
        $("singleRating").value = p.rating;
        $("singleProduct").value = p.product;
      });
    });

    $("singleForm").addEventListener("submit", submitSingleReview);

    document.querySelectorAll("[data-nav]").forEach((link) => {
      link.addEventListener("click", () => {
        const target = link.dataset.nav;
        document.querySelectorAll(".nav-link").forEach((nl) => {
          nl.classList.toggle("active", nl.dataset.nav === target);
        });
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireEvents();
    fetchMode();
    loadDemoData();
  });
})();
