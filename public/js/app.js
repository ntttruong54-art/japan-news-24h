(() => {
  const DATA_URLS = ["/data/news.json", "/public/data/news.json"];
  const INITIAL_FEED_COUNT = 24;
  const LOAD_STEP = 24;

  const FALLBACK_BY_CAT = {
    seiji: "/images/fallbacks/seiji.svg",
    shakai: "/images/fallbacks/shakai.svg",
    keizai: "/images/fallbacks/keizai.svg",
    kokusai: "/images/fallbacks/kokusai.svg",
    tech: "/images/fallbacks/tech.svg",
    sports: "/images/fallbacks/sports.svg",
    culture: "/images/fallbacks/culture.svg",
  };

  const state = {
    payload: null,
    articles: [],
    selectedCategory: "all",
    selectedSource: "all",
    hotOnly: false,
    searchQuery: "",
    visibleLimit: INITIAL_FEED_COUNT,
    activeModalArticle: null,
  };

  const el = {
    lastUpdatedStatus: document.getElementById("lastUpdatedStatus"),
    tokyoClock: document.getElementById("tokyoClock"),
    totalArticlesPill: document.getElementById("totalArticlesPill"),
    brandResetBtn: document.getElementById("brandResetBtn"),
    searchInput: document.getElementById("searchInput"),
    clearSearchBtn: document.getElementById("clearSearchBtn"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),
    themeIcon: document.getElementById("themeIcon"),
    categoryTabs: document.getElementById("categoryTabs"),
    sourceChips: document.getElementById("sourceChips"),
    hotOnlyBtn: document.getElementById("hotOnlyBtn"),
    loadingState: document.getElementById("loadingState"),
    errorState: document.getElementById("errorState"),
    errorMessage: document.getElementById("errorMessage"),
    retryBtn: document.getElementById("retryBtn"),
    heroSection: document.getElementById("heroSection"),
    heroTimestampHint: document.getElementById("heroTimestampHint"),
    heroLeadCard: document.getElementById("heroLeadCard"),
    heroSideList: document.getElementById("heroSideList"),
    feedSection: document.getElementById("feedSection"),
    feedHeading: document.getElementById("feedHeading"),
    resultCountLabel: document.getElementById("resultCountLabel"),
    resetFiltersBtn: document.getElementById("resetFiltersBtn"),
    emptyResultState: document.getElementById("emptyResultState"),
    emptyResetBtn: document.getElementById("emptyResetBtn"),
    newsGrid: document.getElementById("newsGrid"),
    loadMoreWrap: document.getElementById("loadMoreWrap"),
    loadMoreBtn: document.getElementById("loadMoreBtn"),
    articleModal: document.getElementById("articleModal"),
    modalBadges: document.getElementById("modalBadges"),
    closeModalBtn: document.getElementById("closeModalBtn"),
    modalImage: document.getElementById("modalImage"),
    modalTitle: document.getElementById("modalTitle"),
    modalMeta: document.getElementById("modalMeta"),
    modalSummary: document.getElementById("modalSummary"),
    modalOriginalLink: document.getElementById("modalOriginalLink"),
    copyArticleLinkBtn: document.getElementById("copyArticleLinkBtn"),
    copyArticleJsonBtn: document.getElementById("copyArticleJsonBtn"),
    modalRelatedWrap: document.getElementById("modalRelatedWrap"),
    modalRelatedList: document.getElementById("modalRelatedList"),
    toast: document.getElementById("toast"),
  };

  function escapeHtml(str) {
    return (str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getFallbackImage(category) {
    return FALLBACK_BY_CAT[category] || FALLBACK_BY_CAT.shakai;
  }

  function formatShortJst(isoStr, fallbackDisplay) {
    if (!isoStr) return fallbackDisplay || "";
    try {
      const d = new Date(isoStr);
      if (Number.isNaN(d.getTime())) return fallbackDisplay || "";
      const parts = new Intl.DateTimeFormat("ja-JP", {
        timeZone: "Asia/Tokyo",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).formatToParts(d);
      const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
      return `${map.month}/${map.day} ${map.hour}:${map.minute} JST`;
    } catch (_) {
      return fallbackDisplay || "";
    }
  }

  function updateTokyoClock() {
    try {
      const nowStr = new Intl.DateTimeFormat("ja-JP", {
        timeZone: "Asia/Tokyo",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).format(new Date());
      el.tokyoClock.textContent = `Giờ Tokyo: ${nowStr} (JST)`;
    } catch (_) {}
  }

  let toastTimer = null;
  function showToast(msg) {
    el.toast.textContent = msg;
    el.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.toast.classList.add("hidden"), 2400);
  }

  function attachImgFallback(container) {
    container.querySelectorAll("img[data-fallback]").forEach((img) => {
      img.addEventListener(
        "error",
        () => {
          const fb = img.getAttribute("data-fallback");
          if (fb && img.src !== fb) {
            img.src = fb;
          }
        },
        { once: true }
      );
    });
  }

  function renderCategoryTabs() {
    const cats = state.payload?.categories || [];
    const total = state.articles.length;
    const allTab = `
      <button class="cat-tab ${state.selectedCategory === "all" ? "active" : ""}" data-cat="all" role="tab">
        <span>Tất cả</span>
        <span class="cat-jp">すべて</span>
        <span class="cat-count">${total}</span>
      </button>
    `;
    const otherTabs = cats
      .filter((c) => c.count > 0)
      .map(
        (c) => `
          <button class="cat-tab ${state.selectedCategory === c.id ? "active" : ""}" data-cat="${escapeHtml(c.id)}" role="tab">
            <span>${escapeHtml(c.vi)}</span>
            <span class="cat-jp">${escapeHtml(c.jp)}</span>
            <span class="cat-count">${c.count}</span>
          </button>
        `
      )
      .join("");

    el.categoryTabs.innerHTML = allTab + otherTabs;
    el.categoryTabs.querySelectorAll(".cat-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedCategory = btn.getAttribute("data-cat");
        state.visibleLimit = INITIAL_FEED_COUNT;
        renderCategoryTabs();
        renderView();
      });
    });
  }

  function renderSourceChips() {
    const sources = state.payload?.sources || [];
    const allBtn = `
      <button class="source-chip ${state.selectedSource === "all" ? "active" : ""}" data-src="all" type="button">
        Tất cả nguồn
      </button>
    `;
    const chips = sources
      .map(
        (s) => `
          <button class="source-chip ${state.selectedSource === s.name ? "active" : ""}" data-src="${escapeHtml(s.name)}" type="button">
            ${escapeHtml(s.name)} (${s.count})
          </button>
        `
      )
      .join("");

    el.sourceChips.innerHTML = allBtn + chips;
    el.sourceChips.querySelectorAll(".source-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.selectedSource = chip.getAttribute("data-src");
        state.visibleLimit = INITIAL_FEED_COUNT;
        renderSourceChips();
        renderView();
      });
    });
  }

  function getFilteredArticles() {
    const q = state.searchQuery.trim().toLowerCase();
    return state.articles.filter((a) => {
      if (state.selectedCategory !== "all" && a.category !== state.selectedCategory) {
        return false;
      }
      if (state.selectedSource !== "all" && a.source !== state.selectedSource) {
        return false;
      }
      if (state.hotOnly && !a.is_hot) {
        return false;
      }
      if (q) {
        const hay = `${a.title} ${a.summary} ${a.source} ${a.category_vi} ${a.category_jp}`.toLowerCase();
        return hay.includes(q);
      }
      return true;
    });
  }

  function renderHeroSection(allArticles) {
    const isDefaultOverview =
      state.selectedCategory === "all" &&
      state.selectedSource === "all" &&
      !state.hotOnly &&
      !state.searchQuery.trim();

    if (!isDefaultOverview || allArticles.length === 0) {
      el.heroSection.classList.add("hidden");
      return new Set();
    }

    // Ưu tiên tin HOT có ảnh thật cho vị trí Lead nổi bật nhất
    const hotList = allArticles.filter((a) => a.is_hot);
    const pool = hotList.length >= 5 ? hotList : allArticles;
    const lead = pool.find((a) => a.has_real_thumbnail) || pool[0];
    const side = pool.filter((a) => a.id !== lead.id).slice(0, 4);
    const usedIds = new Set([lead.id, ...side.map((s) => s.id)]);

    el.heroSection.classList.remove("hidden");
    el.heroTimestampHint.textContent = `Cập nhật: ${state.payload?.last_updated_jst || ""}`;

    const leadFb = getFallbackImage(lead.category);
    el.heroLeadCard.setAttribute("data-id", lead.id);
    el.heroLeadCard.innerHTML = `
      <div class="hero-lead-media">
        <img src="${escapeHtml(lead.thumbnail)}" data-fallback="${escapeHtml(leadFb)}" alt="${escapeHtml(lead.title)}" referrerpolicy="no-referrer" />
        <div class="media-overlay-badges">
          <span class="badge-breaking">速報 / HOT</span>
          <span class="badge-cat">${escapeHtml(lead.category_jp)}・${escapeHtml(lead.category_vi)}</span>
        </div>
      </div>
      <div class="hero-lead-body">
        <h3 class="hero-lead-title">${escapeHtml(lead.title)}</h3>
        <p class="hero-lead-summary">${escapeHtml(lead.summary)}</p>
        <div class="card-meta-line">
          <span class="source-tag">${escapeHtml(lead.source)}</span>
          <span>${escapeHtml(formatShortJst(lead.published_at, lead.published_jst))}</span>
        </div>
      </div>
    `;

    el.heroSideList.innerHTML = side
      .map((item) => {
        const fb = getFallbackImage(item.category);
        return `
          <article class="hero-side-card" data-id="${escapeHtml(item.id)}">
            <img class="hero-side-thumb" src="${escapeHtml(item.thumbnail)}" data-fallback="${escapeHtml(fb)}" alt="${escapeHtml(item.title)}" referrerpolicy="no-referrer" loading="lazy" />
            <div class="hero-side-info">
              <div class="hero-side-top">
                <span class="badge-breaking">速報 / HOT</span>
                <span class="badge-cat">${escapeHtml(item.category_vi)}</span>
              </div>
              <h3 class="hero-side-title">${escapeHtml(item.title)}</h3>
              <div class="card-meta-line">
                <span class="source-tag">${escapeHtml(item.source)}</span>
                <span>${escapeHtml(formatShortJst(item.published_at, item.published_jst))}</span>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    attachImgFallback(el.heroSection);
    el.heroLeadCard.onclick = () => openArticleModal(lead);
    el.heroSideList.querySelectorAll(".hero-side-card").forEach((node) => {
      node.addEventListener("click", () => {
        const found = state.articles.find((a) => a.id === node.getAttribute("data-id"));
        if (found) openArticleModal(found);
      });
    });

    return usedIds;
  }

  function renderView() {
    const filtered = getFilteredArticles();
    const heroIds = renderHeroSection(state.articles);

    // Nếu đang ở màn hình tổng quan mặc định, loại 5 bài Hero khỏi lưới bên dưới để tránh trùng lặp trực quan
    const listForGrid = heroIds.size > 0 ? filtered.filter((a) => !heroIds.has(a.id)) : filtered;

    const hasActiveFilter =
      state.selectedCategory !== "all" ||
      state.selectedSource !== "all" ||
      state.hotOnly ||
      Boolean(state.searchQuery.trim());

    el.resetFiltersBtn.classList.toggle("hidden", !hasActiveFilter);

    if (state.searchQuery.trim()) {
      el.feedHeading.textContent = `Kết quả tìm kiếm: "${state.searchQuery.trim()}"`;
    } else if (state.selectedCategory !== "all") {
      const cObj = (state.payload?.categories || []).find((c) => c.id === state.selectedCategory);
      el.feedHeading.textContent = cObj ? `${cObj.vi} (${cObj.jp})` : "Tin theo chuyên mục";
    } else if (state.hotOnly) {
      el.feedHeading.textContent = "Tin nóng 速報 / HOT mới nhất";
    } else {
      el.feedHeading.textContent = "Tin tức mới nhất từ Nhật Bản";
    }

    el.resultCountLabel.textContent = `${filtered.length} bài viết`;

    if (listForGrid.length === 0) {
      el.newsGrid.innerHTML = "";
      el.emptyResultState.classList.remove("hidden");
      el.loadMoreWrap.classList.add("hidden");
      return;
    }

    el.emptyResultState.classList.add("hidden");
    const visibleItems = listForGrid.slice(0, state.visibleLimit);

    el.newsGrid.innerHTML = visibleItems
      .map((item) => {
        const fb = getFallbackImage(item.category);
        const hotPill = item.is_hot ? `<span class="badge-breaking">速報 / HOT</span>` : "";
        return `
          <article class="news-card" data-id="${escapeHtml(item.id)}">
            <div class="news-card-media">
              <img src="${escapeHtml(item.thumbnail)}" data-fallback="${escapeHtml(fb)}" alt="${escapeHtml(item.title)}" referrerpolicy="no-referrer" loading="lazy" />
            </div>
            <div class="news-card-body">
              <div class="news-card-badges">
                ${hotPill}
                <span class="badge-cat">${escapeHtml(item.category_jp)}・${escapeHtml(item.category_vi)}</span>
              </div>
              <h3 class="news-card-title">${escapeHtml(item.title)}</h3>
              <p class="news-card-summary">${escapeHtml(item.summary)}</p>
              <div class="card-meta-line">
                <span class="source-tag">${escapeHtml(item.source)}</span>
                <span>${escapeHtml(formatShortJst(item.published_at, item.published_jst))}</span>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    attachImgFallback(el.newsGrid);
    el.newsGrid.querySelectorAll(".news-card").forEach((card) => {
      card.addEventListener("click", () => {
        const found = state.articles.find((a) => a.id === card.getAttribute("data-id"));
        if (found) openArticleModal(found);
      });
    });

    const remaining = listForGrid.length - visibleItems.length;
    if (remaining > 0) {
      el.loadMoreWrap.classList.remove("hidden");
      el.loadMoreBtn.textContent = `Xem thêm tin (${remaining} bài còn lại)`;
    } else {
      el.loadMoreWrap.classList.add("hidden");
    }
  }

  function openArticleModal(article) {
    state.activeModalArticle = article;
    const fb = getFallbackImage(article.category);

    el.modalBadges.innerHTML = `
      ${article.is_hot ? '<span class="badge-breaking">速報 / HOT</span>' : ""}
      <span class="badge-cat">${escapeHtml(article.category_jp)}・${escapeHtml(article.category_vi)}</span>
      <span class="source-chip active">${escapeHtml(article.source)}</span>
    `;

    el.modalImage.src = article.thumbnail || fb;
    el.modalImage.alt = article.title;
    el.modalImage.onerror = () => {
      el.modalImage.src = fb;
    };

    el.modalTitle.textContent = article.title;
    el.modalMeta.innerHTML = `
      <span><strong>Nguồn:</strong> ${escapeHtml(article.source)}</span>
      <span>•</span>
      <span><strong>Xuất bản:</strong> ${escapeHtml(article.published_jst || article.published_at)}</span>
      <span>•</span>
      <span><strong>ID:</strong> ${escapeHtml(article.id)}</span>
    `;
    el.modalSummary.textContent = article.summary;
    el.modalOriginalLink.href = article.link;
    el.modalOriginalLink.textContent = `Đọc bài gốc tại ${article.source} ↗`;

    // Tin liên quan cùng chuyên mục
    const related = state.articles
      .filter((a) => a.category === article.category && a.id !== article.id)
      .slice(0, 3);

    if (related.length > 0) {
      el.modalRelatedWrap.classList.remove("hidden");
      el.modalRelatedList.innerHTML = related
        .map(
          (r) => `
            <button class="related-item" data-id="${escapeHtml(r.id)}" type="button">
              <span>${escapeHtml(r.title)}</span>
              <span class="related-time">${escapeHtml(formatShortJst(r.published_at, r.published_jst))}</span>
            </button>
          `
        )
        .join("");

      el.modalRelatedList.querySelectorAll(".related-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const nextArt = state.articles.find((a) => a.id === btn.getAttribute("data-id"));
          if (nextArt) openArticleModal(nextArt);
        });
      });
    } else {
      el.modalRelatedWrap.classList.add("hidden");
    }

    el.articleModal.classList.remove("hidden");
    document.body.style.overflow = "hidden";
  }

  function closeArticleModal() {
    el.articleModal.classList.add("hidden");
    document.body.style.overflow = "";
    state.activeModalArticle = null;
  }

  function resetAllFilters() {
    state.selectedCategory = "all";
    state.selectedSource = "all";
    state.hotOnly = false;
    state.searchQuery = "";
    state.visibleLimit = INITIAL_FEED_COUNT;
    el.searchInput.value = "";
    el.clearSearchBtn.classList.add("hidden");
    el.hotOnlyBtn.classList.remove("active");
    el.hotOnlyBtn.setAttribute("aria-pressed", "false");
    renderCategoryTabs();
    renderSourceChips();
    renderView();
  }

  async function loadNewsData() {
    el.loadingState.classList.remove("hidden");
    el.errorState.classList.add("hidden");
    el.heroSection.classList.add("hidden");
    el.feedSection.classList.add("hidden");

    try {
      const bust = Math.floor(Date.now() / 60000);
      let data = null;
      let lastErr = null;
      for (const baseUrl of DATA_URLS) {
        try {
          const resp = await fetch(`${baseUrl}?v=${bust}`);
          if (resp.ok) {
            data = await resp.json();
            break;
          }
          lastErr = new Error(`HTTP ${resp.status} (${baseUrl})`);
        } catch (e) {
          lastErr = e;
        }
      }
      if (!data) throw lastErr || new Error("Không tải được news.json");

      state.payload = data;
      state.articles = Array.isArray(data.articles) ? data.articles : [];

      const hhmm = data.last_updated_hhmm || "--:--";
      el.lastUpdatedStatus.textContent = `Cập nhật lúc: ${hhmm} (JST)`;
      el.lastUpdatedStatus.title = data.last_updated_jst || "";
      el.totalArticlesPill.textContent = `${state.articles.length} bài mới nhất`;

      el.loadingState.classList.add("hidden");
      el.feedSection.classList.remove("hidden");

      renderCategoryTabs();
      renderSourceChips();
      renderView();
    } catch (err) {
      el.loadingState.classList.add("hidden");
      el.errorState.classList.remove("hidden");
      el.errorMessage.textContent = `Không thể tải dữ liệu bản tin (${err.message}).`;
    }
  }

  // --- Sự kiện tương tác ---
  el.searchInput.addEventListener("input", () => {
    state.searchQuery = el.searchInput.value;
    state.visibleLimit = INITIAL_FEED_COUNT;
    el.clearSearchBtn.classList.toggle("hidden", !state.searchQuery);
    renderView();
  });

  el.clearSearchBtn.addEventListener("click", () => {
    state.searchQuery = "";
    el.searchInput.value = "";
    el.clearSearchBtn.classList.add("hidden");
    renderView();
    el.searchInput.focus();
  });

  el.hotOnlyBtn.addEventListener("click", () => {
    state.hotOnly = !state.hotOnly;
    state.visibleLimit = INITIAL_FEED_COUNT;
    el.hotOnlyBtn.classList.toggle("active", state.hotOnly);
    el.hotOnlyBtn.setAttribute("aria-pressed", String(state.hotOnly));
    renderView();
  });

  el.loadMoreBtn.addEventListener("click", () => {
    state.visibleLimit += LOAD_STEP;
    renderView();
  });

  el.resetFiltersBtn.addEventListener("click", resetAllFilters);
  el.emptyResetBtn.addEventListener("click", resetAllFilters);
  el.brandResetBtn.addEventListener("click", (e) => {
    e.preventDefault();
    resetAllFilters();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  el.retryBtn.addEventListener("click", loadNewsData);

  el.closeModalBtn.addEventListener("click", closeArticleModal);
  el.articleModal.addEventListener("click", (e) => {
    if (e.target === el.articleModal) closeArticleModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !el.articleModal.classList.contains("hidden")) {
      closeArticleModal();
    }
  });

  el.copyArticleLinkBtn.addEventListener("click", async () => {
    if (!state.activeModalArticle) return;
    try {
      await navigator.clipboard.writeText(state.activeModalArticle.link);
      showToast("Đã sao chép đường dẫn bài báo gốc!");
    } catch (_) {
      showToast("Không thể sao chép tự động trên trình duyệt này.");
    }
  });

  el.copyArticleJsonBtn.addEventListener("click", async () => {
    if (!state.activeModalArticle) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(state.activeModalArticle, null, 2));
      showToast("Đã sao chép JSON bài viết cho công cụ làm Shorts!");
    } catch (_) {
      showToast("Không thể sao chép tự động trên trình duyệt này.");
    }
  });

  // Dark / Light mode persistence
  const savedTheme = localStorage.getItem("jn24h_theme");
  if (savedTheme === "dark") {
    document.body.classList.add("dark-mode");
    el.themeIcon.textContent = "☀️";
  }

  el.themeToggleBtn.addEventListener("click", () => {
    const isDark = document.body.classList.toggle("dark-mode");
    el.themeIcon.textContent = isDark ? "☀️" : "🌙";
    localStorage.setItem("jn24h_theme", isDark ? "dark" : "light");
  });

  updateTokyoClock();
  setInterval(updateTokyoClock, 30000);
  loadNewsData();
})();
