(() => {
  "use strict";

  const state = {
    overview: null,
    statusFilter: "ALL",
    locationFilter: "ALL",
    searchQuery: "",
    reviewFilter: "ALL",
    mailFilter: "unread",
    tourFilter: "ALL",
  };

  const BASE_TITLE = "AIエージェント統制ダッシュボード | ConoHa VPS";

  // ---------- Utilities ----------
  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function safeUrl(raw) {
    const trimmed = String(raw || "").trim();
    if (!trimmed) return "";
    if (/^(https?:\/\/|\/)/i.test(trimmed)) return trimmed;
    return "";
  }

  function statusBadgeClass(status) {
    switch (status) {
      case "稼働中":
      case "承認":
      case "success":
        return "badge badge-active";
      case "エラー":
      case "差し戻し":
      case "error":
        return "badge badge-error";
      case "保留":
        return "badge badge-hold";
      case "構想中":
      case "未確認":
      case "running":
        return "badge badge-planned";
      default:
        return "badge badge-stopped";
    }
  }

  let toastTimer = null;
  function showToast(message) {
    const el = document.getElementById("toast");
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
    }, 2800);
  }

  async function apiFetch(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body.detail) detail = body.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res.json();
  }

  // ---------- Renderers ----------
  function renderHeaderAndKpi(data) {
    const pill = document.getElementById("vpsStatusPill");
    if (data.vps_live_detected) {
      pill.textContent = "ConoHa VPS ライブ監視中";
      pill.className = "pill pill-live";
    } else {
      pill.textContent = "台帳＋DBモード";
      pill.className = "pill pill-muted";
    }
    document.getElementById("lastSyncedAt").textContent = data.generated_at || "—";

    const c = data.counts || {};
    document.getElementById("kpiActive").textContent = c.active ?? 0;
    document.getElementById("kpiStopped").textContent = c.stopped ?? 0;
    document.getElementById("kpiError").textContent = c.error ?? 0;
    document.getElementById("kpiPendingOutputs").textContent = c.pending_reviews ?? 0;
    document.getElementById("plannedCount").textContent = c.planned ?? 0;

    // カスタムツアー未対応件数＆バナー反映
    const pendingTours = c.pending_tour_requests ?? 0;
    const totalTours = c.tour_requests_total ?? 0;
    const kpiToursEl = document.getElementById("kpiPendingTours");
    if (kpiToursEl) {
      kpiToursEl.textContent = pendingTours;
      document.getElementById("kpiTourCard").classList.toggle("has-pending", pendingTours > 0);
      document.getElementById("kpiTourHint").textContent =
        totalTours > 0 ? `累計 ${totalTours}件（クリックで確認）` : "受付フォーム即時通知";
    }
    const tourBanner = document.getElementById("tourAlertBanner");
    if (tourBanner) {
      if (pendingTours > 0) {
        document.getElementById("tourBannerText").textContent =
          `新着・未対応のカスタムツアー申込が ${pendingTours} 件あります！`;
        tourBanner.hidden = false;
      } else {
        tourBanner.hidden = true;
      }
    }

    // メール未確認件数＆通知バナー＆タブタイトル反映
    const unreadMails = c.unread_mails ?? 0;
    document.getElementById("kpiUnreadMails").textContent = unreadMails;
    const mailCard = document.getElementById("kpiMailCard");
    mailCard.classList.toggle("has-unread", unreadMails > 0);
    const totalAttention = pendingTours + unreadMails;
    document.title = totalAttention > 0 ? `(${totalAttention}) ${BASE_TITLE}` : BASE_TITLE;

    const banner = document.getElementById("mailAlertBanner");
    if (unreadMails > 0) {
      document.getElementById("mailBannerText").textContent =
        `新着・未確認メールが ${unreadMails} 件あります`;
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }
  }

  function renderTourRequests(data) {
    const listEl = document.getElementById("tourRequestsList");
    const badgeEl = document.getElementById("tourPendingBadge");
    if (!listEl) return;

    const allReqs = data.tour_requests || [];
    const pendingCount = allReqs.filter((t) => t.status === "未対応").length;

    if (badgeEl) {
      badgeEl.textContent = `未対応 ${pendingCount}件 / 全${allReqs.length}件`;
      badgeEl.className = pendingCount > 0 ? "badge badge-error" : "badge badge-active";
    }

    const filtered = allReqs.filter((t) => {
      if (state.tourFilter !== "ALL" && t.status !== state.tourFilter) return false;
      return true;
    });

    if (filtered.length === 0) {
      listEl.innerHTML =
        state.tourFilter === "ALL"
          ? '<p class="empty-state">カスタムツアー申込はまだ届いていません（フォーム送信時に自動でここへ即時表示されます）。</p>'
          : `<p class="empty-state">「${escapeHtml(state.tourFilter)}」のカスタムツアー申込はありません。</p>`;
      return;
    }

    const tourStatuses = ["未対応", "決済URL送付済", "制作中", "納品済", "キャンセル"];
    listEl.innerHTML = filtered
      .map((t) => {
        const isPending = t.status === "未対応";
        const priceText =
          t.invoice_amount_usd && /^\d+$/.test(String(t.invoice_amount_usd))
            ? `$${t.invoice_amount_usd} USD`
            : t.invoice_amount_usd || "要見積";
        const discountTag =
          Number(t.discount_applied) === 1 && t.discount_code
            ? `<span class="tour-price-tag">${escapeHtml(priceText)}（割引: ${escapeHtml(t.discount_code)}）</span>`
            : `<span class="tour-price-tag">${escapeHtml(priceText)}</span>`;
        const refTag = t.ref
          ? `<span class="tour-ref-tag">ref: ${escapeHtml(t.ref)}</span>`
          : "";
        const statusBtns = tourStatuses
          .map(
            (st) => `
            <button type="button"
              class="tour-status-btn ${t.status === st ? "is-selected" : ""}"
              data-tour-status-id="${t.id}"
              data-tour-val="${st}">
              ${st}
            </button>`
          )
          .join("");
        const mailtoHref = t.email
          ? `mailto:${encodeURIComponent(t.email)}?subject=${encodeURIComponent(
              `Re: Your Custom Japan Tour Request & Payment Link (${t.request_id})`
            )}`
          : "";
        const emailHtml = mailtoHref
          ? `<a class="output-link" href="${escapeHtml(mailtoHref)}">${escapeHtml(t.email)}</a>`
          : "—";
        const updatedNote = t.updated_at
          ? `<span class="reviewed-at">最終更新: ${escapeHtml(t.updated_at)}</span>`
          : `<span class="reviewed-at">新規受付・未対応</span>`;

        return `
          <article class="tour-card ${isPending ? "is-pending" : ""}" data-tour-card-id="${t.id}">
            <div class="tour-card-top">
              <div class="mail-badges">
                ${isPending ? '<span class="tour-new-tag">NEW 申込</span>' : `<span class="badge badge-active">${escapeHtml(t.status)}</span>`}
                <strong class="cell-mono">${escapeHtml(t.request_id)}</strong>
                ${discountTag}
                <span class="mail-cat-tag">${escapeHtml(t.itinerary_days || "日数未指定")}</span>
                ${refTag}
              </div>
              <time class="cell-mono">${escapeHtml(t.submitted_at)}</time>
            </div>
            <div class="tour-meta-grid">
              <div class="tour-meta-item">
                <span class="tour-meta-label">旅行日程</span>
                <span>${escapeHtml(t.travel_dates || "—")}</span>
              </div>
              <div class="tour-meta-item">
                <span class="tour-meta-label">人数・年齢層</span>
                <span>${escapeHtml(t.group_size_ages || "—")}</span>
              </div>
              <div class="tour-meta-item">
                <span class="tour-meta-label">希望PDF言語</span>
                <span>${escapeHtml(t.preferred_language || "—")}</span>
              </div>
              <div class="tour-meta-item">
                <span class="tour-meta-label">食事制限・NG食材</span>
                <span>${escapeHtml(t.dietary_restrictions || "なし")}</span>
              </div>
              <div class="tour-meta-item">
                <span class="tour-meta-label">お客様メール</span>
                <span>${emailHtml}</span>
              </div>
            </div>
            <p class="tour-interests">${escapeHtml(t.must_visit_interests || "（要望の記載なし）")}</p>
            <div class="review-box">
              <div class="review-buttons" role="group" aria-label="対応ステータス">
                ${statusBtns}
              </div>
              <div class="memo-row">
                <textarea class="memo-input" rows="2" data-tour-memo-for="${t.id}" placeholder="決済URL送付日時・制作進捗・特記事項メモ...">${escapeHtml(t.master_memo || "")}</textarea>
                <button type="button" class="btn btn-primary btn-sm" data-save-tour="${t.id}">保存</button>
              </div>
              <div class="mail-card-actions">
                ${updatedNote}
                <button type="button" class="btn btn-secondary btn-sm" data-promote-tour="${t.id}">
                  アウトプット承認へ転記
                </button>
                <a class="output-link" href="https://mail.google.com/mail/u/0/#inbox" target="_blank" rel="noopener noreferrer">
                  ↗ Gmailで返信する
                </a>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderBriefing(data) {
    const b = data.latest_briefing;
    const badge = document.getElementById("briefingHealthBadge");
    const createdEl = document.getElementById("briefingCreatedAt");
    const engineEl = document.getElementById("briefingEngine");
    const bodyEl = document.getElementById("briefingBody");

    if (!b) {
      badge.textContent = "未生成";
      badge.className = "badge badge-stopped";
      createdEl.textContent = "—";
      engineEl.textContent = "—";
      bodyEl.innerHTML =
        '<p class="empty-state">まだブリーフィングがありません。「▶ 今すぐ統括ブリーフィング生成」を押すと、全エージェント・メール・承認待ちを横断要約します。</p>';
      return;
    }

    const health = b.health_level || "正常";
    badge.textContent = health;
    if (health === "要即時対応") badge.className = "badge badge-error";
    else if (health === "要注意") badge.className = "badge badge-hold";
    else badge.className = "badge badge-active";

    createdEl.textContent = b.created_at || "—";
    engineEl.textContent = b.engine || "—";

    const actions = Array.isArray(b.priority_actions) ? b.priority_actions : [];
    const actionsHtml = actions.length
      ? `<h3 class="briefing-actions-title">今日マスターが判断・確認すべきこと（優先度順）</h3>
         <div class="briefing-actions-grid">
           ${actions
             .map((act) => {
               const pr = act.priority || "中";
               const prCls = pr === "高" ? "prio-high" : pr === "中" ? "prio-mid" : "prio-low";
               return `
                 <article class="action-card" data-priority="${escapeHtml(pr)}">
                   <div class="action-card-head">
                     <span class="prio-pill ${prCls}">優先度: ${escapeHtml(pr)}</span>
                     <span>${escapeHtml(act.target || "")}</span>
                   </div>
                   <p class="action-reason">${escapeHtml(act.reason || "")}</p>
                   <p class="action-rec">推奨: ${escapeHtml(act.recommended_action || "")}</p>
                 </article>
               `;
             })
             .join("")}
         </div>`
      : "";

    bodyEl.innerHTML = `
      <div class="briefing-summary-box">${escapeHtml(b.executive_summary || "")}</div>
      ${actionsHtml}
    `;
  }

  function renderMailAlerts(data) {
    const mw = data.mail_watcher || {};
    const statusEl = document.getElementById("mailWatcherStatus");
    const setupNotice = document.getElementById("mailSetupNotice");
    document.getElementById("mailLastSyncAt").textContent = mw.last_sync_at || "未実行";

    if (!mw.configured) {
      statusEl.textContent = "Gmail未連携（Webhook受信のみ稼働）";
      statusEl.className = "mail-sync-status is-warn";
      setupNotice.hidden = false;
    } else if (mw.last_sync_status === "error") {
      statusEl.textContent = `接続エラー: ${mw.last_sync_error || "詳細不明"}`;
      statusEl.className = "mail-sync-status is-err";
      setupNotice.hidden = true;
    } else {
      statusEl.textContent = `Gmail自動監視中（${Math.round((mw.poll_interval_sec || 180) / 60)}分間隔）`;
      statusEl.className = "mail-sync-status is-ok";
      setupNotice.hidden = true;
    }

    const listEl = document.getElementById("mailAlertsList");
    const allMails = data.mail_alerts || [];
    const filtered = allMails.filter((m) => {
      if (state.mailFilter === "unread") return Number(m.is_read) === 0;
      return true;
    });

    if (filtered.length === 0) {
      listEl.innerHTML =
        state.mailFilter === "unread"
          ? '<p class="empty-state">未確認のエージェント・サイト関連メールはありません。</p>'
          : '<p class="empty-state">受信メール通知の履歴はまだありません。</p>';
      return;
    }

    listEl.innerHTML = filtered
      .map((m) => {
        const isUnread = Number(m.is_read) === 0;
        const toggleLabel = isUnread ? "確認済みにする" : "未確認に戻す";
        const nextReadVal = isUnread ? "true" : "false";
        return `
          <article class="mail-card ${isUnread ? "is-unread" : ""}">
            <div class="mail-card-top">
              <div class="mail-badges">
                ${isUnread ? '<span class="mail-new-tag">NEW</span>' : '<span class="badge badge-stopped">確認済み</span>'}
                <span class="mail-cat-tag">${escapeHtml(m.category)}</span>
                <span class="mail-sender">From: ${escapeHtml(m.sender)}</span>
              </div>
              <time class="cell-mono">${escapeHtml(m.received_at)}</time>
            </div>
            <h3 class="mail-subject">${escapeHtml(m.subject)}</h3>
            <p class="mail-snippet">${escapeHtml(m.snippet || "（本文抜粋なし）")}</p>
            <div class="mail-card-actions">
              <button type="button" class="btn ${isUnread ? "btn-primary" : "btn-secondary"} btn-sm"
                data-toggle-mail-read="${m.id}" data-next-read="${nextReadVal}">
                ${toggleLabel}
              </button>
              <button type="button" class="btn btn-secondary btn-sm" data-promote-mail="${m.id}">
                アウトプット承認へ転記
              </button>
              <a class="output-link" href="https://mail.google.com/mail/u/0/#inbox" target="_blank" rel="noopener noreferrer">
                ↗ Gmailで開く
              </a>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderAgentsTable() {
    const tbody = document.getElementById("agentsTableBody");
    const agents = (state.overview && state.overview.agents) || [];
    const q = state.searchQuery.trim().toLowerCase();

    const filtered = agents.filter((ag) => {
      if (state.statusFilter !== "ALL" && ag.status !== state.statusFilter) return false;
      if (state.locationFilter !== "ALL" && ag.location_group !== state.locationFilter) return false;
      if (q) {
        const hay = `${ag.name} ${ag.domain} ${ag.location} ${ag.output} ${ag.id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">該当するエージェントがありません。</td></tr>';
      return;
    }

    tbody.innerHTML = filtered
      .map((ag) => {
        const liveNote = ag.vps_live_detail
          ? `<span class="cell-sub">${escapeHtml(ag.vps_live_detail)}</span>`
          : "";
        const lastMsg = ag.last_message
          ? `<span class="cell-sub">${escapeHtml(ag.last_message)}</span>`
          : "";
        return `
          <tr>
            <th scope="row">
              <span class="agent-name">${escapeHtml(ag.name)}</span>
              <span class="agent-domain">${escapeHtml(ag.domain)}</span>
            </th>
            <td>
              <span class="${statusBadgeClass(ag.status)}">${escapeHtml(ag.status)}</span>
              ${liveNote}
            </td>
            <td>
              <span>${escapeHtml(ag.location_group)}</span>
              <span class="cell-sub">${escapeHtml(ag.location)}</span>
            </td>
            <td>
              <span class="cell-mono">${escapeHtml(ag.last_run_at || "—")}</span>
              ${lastMsg}
            </td>
            <td>
              <span>${escapeHtml(ag.next_run_at || "—")}</span>
              <span class="cell-sub">${escapeHtml(ag.schedule)}</span>
            </td>
            <td>
              <span>${escapeHtml(ag.output)}</span>
              <div class="row-actions">
                <button type="button" class="btn btn-secondary btn-sm" data-edit-agent="${escapeHtml(ag.id)}">状態/予定編集</button>
                <button type="button" class="btn btn-secondary btn-sm" data-quick-log="${escapeHtml(ag.id)}">ログ記録</button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderOutputsBoard() {
    const grid = document.getElementById("outputsGrid");
    const outputs = (state.overview && state.overview.outputs) || [];

    const filtered = outputs.filter((o) => {
      if (state.reviewFilter !== "ALL" && o.review_status !== state.reviewFilter) return false;
      return true;
    });

    if (filtered.length === 0) {
      grid.innerHTML = '<p class="empty-state">表示できるアウトプットがありません。</p>';
      return;
    }

    grid.innerHTML = filtered
      .map((o) => {
        const href = safeUrl(o.link_url);
        const linkHtml = href
          ? `<a class="output-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">↗ ${escapeHtml(href)}</a>`
          : "";
        const statuses = ["承認", "保留", "差し戻し", "未確認"];
        const buttonsHtml = statuses
          .map(
            (st) => `
            <button type="button"
              class="rev-btn ${o.review_status === st ? "is-selected" : ""}"
              data-review-id="${o.id}"
              data-val="${st}">
              ${st}
            </button>`
          )
          .join("");
        const reviewedNote = o.reviewed_at
          ? `<span class="reviewed-at">最終判断: ${escapeHtml(o.reviewed_at)}</span>`
          : `<span class="reviewed-at">未レビュー</span>`;

        return `
          <article class="output-card" data-output-id="${o.id}" data-review="${escapeHtml(o.review_status)}">
            <div class="output-meta">
              <span>${escapeHtml(o.agent_name || o.agent_id)}</span>
              <time>${escapeHtml(o.created_at)}</time>
            </div>
            <h3 class="output-title">${escapeHtml(o.title)}</h3>
            <p class="output-summary">${escapeHtml(o.summary || "（要約なし）")}</p>
            ${linkHtml}
            <div class="review-box">
              <div class="review-buttons" role="group" aria-label="マスター判断">
                ${buttonsHtml}
              </div>
              <div class="memo-row">
                <textarea class="memo-input" rows="2" data-memo-for="${o.id}" placeholder="マスターの承認・保留・差し戻しメモを入力...">${escapeHtml(o.master_memo || "")}</textarea>
                <button type="button" class="btn btn-primary btn-sm" data-save-review="${o.id}">保存</button>
              </div>
              ${reviewedNote}
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderRunLogs() {
    const list = document.getElementById("runLogsList");
    const logs = (state.overview && state.overview.run_logs) || [];

    if (logs.length === 0) {
      list.innerHTML = '<li class="empty-state">実行ログはまだありません。</li>';
      return;
    }

    const labelMap = { success: "成功", error: "エラー", running: "実行中" };
    list.innerHTML = logs
      .map(
        (log) => `
        <li class="log-item">
          <span class="${statusBadgeClass(log.status)}">${escapeHtml(labelMap[log.status] || log.status)}</span>
          <div>
            <div class="log-agent">${escapeHtml(log.agent_name || log.agent_id)}</div>
            <div class="log-summary">${escapeHtml(log.summary || "—")}</div>
          </div>
          <time class="log-time">${escapeHtml(log.finished_at || log.started_at)}</time>
        </li>
      `
      )
      .join("");
  }

  function populateAgentSelects() {
    const agents = (state.overview && state.overview.agents) || [];
    const optionsHtml = agents
      .map((ag) => `<option value="${escapeHtml(ag.id)}">${escapeHtml(ag.name)}</option>`)
      .join("");
    document.getElementById("outAgentId").innerHTML = optionsHtml;
    document.getElementById("runAgentId").innerHTML = optionsHtml;
  }

  async function loadOverview(isRefresh = false) {
    try {
      const data = await apiFetch(isRefresh ? "./api/refresh" : "./api/overview", {
        method: isRefresh ? "POST" : "GET",
      });
      state.overview = data;
      renderHeaderAndKpi(data);
      renderTourRequests(data);
      renderBriefing(data);
      renderMailAlerts(data);
      renderAgentsTable();
      renderOutputsBoard();
      renderRunLogs();
      populateAgentSelects();
      if (isRefresh) showToast("台帳とVPS状態を最新化しました");
    } catch (err) {
      showToast(`読込エラー: ${err.message}`);
    }
  }

  // ---------- Dialog Helpers (Modern Web Guidance compliant) ----------
  function setupDialogFallbacks() {
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e, dialog) => {
        const r = dialog.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      for (const dialog of document.querySelectorAll('dialog[closedby="any"]')) {
        let pressedOutside = false;
        dialog.addEventListener("pointerdown", (e) => {
          pressedOutside = outside(e, dialog);
        });
        dialog.addEventListener("pointerup", (e) => {
          if (pressedOutside && outside(e, dialog)) dialog.close();
        });
      }
    }

    for (const dialog of document.querySelectorAll("dialog")) {
      dialog.addEventListener("close", () => {
        dialog.returnValue = "";
      });
    }

    document.addEventListener("click", (e) => {
      const closeBtn = e.target.closest("[data-close-dialog]");
      if (closeBtn) {
        const dlg = document.getElementById(closeBtn.dataset.closeDialog);
        if (dlg && dlg.open) dlg.close();
      }
    });
  }

  function openAgentEditModal(agentId) {
    const ag = (state.overview?.agents || []).find((a) => a.id === agentId);
    if (!ag) return;
    document.getElementById("editAgentId").value = ag.id;
    document.getElementById("editAgentNameDisplay").textContent = ag.name;
    document.getElementById("editStatusOverride").value = ag.has_override ? ag.status : "";
    document.getElementById("editLastRunAt").value = ag.last_run_at === "—" ? "" : ag.last_run_at;
    document.getElementById("editNextRunAt").value = ag.next_run_at === "—" ? "" : ag.next_run_at;
    document.getElementById("editLastMessage").value = ag.last_message || "";
    document.getElementById("agentEditModal").showModal();
  }

  // ---------- Event Wiring ----------
  function bindEvents() {
    document.getElementById("btnRefresh").addEventListener("click", () => loadOverview(true));

    // 統括エージェント（フェーズ1）手動実行ボタン
    const runSupervisor = async (sendEmail, btn) => {
      const originalText = btn.textContent;
      btn.disabled = true;
      btn.textContent = "集計・要約中...";
      try {
        const res = await apiFetch("./api/supervisor/run", {
          method: "POST",
          body: JSON.stringify({ send_email: sendEmail, sync_mail_first: true }),
        });
        const note = sendEmail && res.email_note ? ` / ${res.email_note}` : "";
        showToast(`統括ブリーフィングを生成しました（${res.engine}${note}）`);
        await loadOverview(false);
      } catch (err) {
        showToast(`統括実行エラー: ${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = originalText;
      }
    };
    document.getElementById("btnRunSupervisor").addEventListener("click", (e) =>
      runSupervisor(false, e.currentTarget)
    );
    document.getElementById("btnRunSupervisorEmail").addEventListener("click", (e) =>
      runSupervisor(true, e.currentTarget)
    );

    // カスタムツアー申込関連イベント
    const jumpToursBtn = document.getElementById("btnJumpToTours");
    if (jumpToursBtn) {
      jumpToursBtn.addEventListener("click", () => {
        document.getElementById("tourRequestsSection").scrollIntoView({ behavior: "smooth" });
      });
    }

    document.querySelectorAll("[data-tour-filter]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("[data-tour-filter]").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        state.tourFilter = chip.dataset.tourFilter;
        if (state.overview) renderTourRequests(state.overview);
      });
    });

    const tourListEl = document.getElementById("tourRequestsList");
    if (tourListEl) {
      tourListEl.addEventListener("click", async (e) => {
        const statusBtn = e.target.closest("[data-tour-status-id]");
        if (statusBtn) {
          const card = statusBtn.closest(".tour-card");
          card.querySelectorAll(".tour-status-btn").forEach((b) => b.classList.remove("is-selected"));
          statusBtn.classList.add("is-selected");
          return;
        }

        const saveBtn = e.target.closest("[data-save-tour]");
        if (saveBtn) {
          const rowId = Number(saveBtn.dataset.saveTour);
          const card = saveBtn.closest(".tour-card");
          const selected = card.querySelector(".tour-status-btn.is-selected");
          const nextStatus = selected ? selected.dataset.tourVal : "未対応";
          const memo = card.querySelector(`[data-tour-memo-for="${rowId}"]`).value;

          saveBtn.disabled = true;
          try {
            await apiFetch(`./api/tour-requests/${rowId}`, {
              method: "PATCH",
              body: JSON.stringify({ status: nextStatus, master_memo: memo }),
            });
            showToast(`申込ステータスを「${nextStatus}」に更新しました`);
            await loadOverview(false);
          } catch (err) {
            showToast(`更新エラー: ${err.message}`);
          } finally {
            saveBtn.disabled = false;
          }
          return;
        }

        const promoteBtn = e.target.closest("[data-promote-tour]");
        if (promoteBtn) {
          const rowId = Number(promoteBtn.dataset.promoteTour);
          promoteBtn.disabled = true;
          try {
            await apiFetch(`./api/tour-requests/${rowId}/to-output`, { method: "POST" });
            showToast("アウトプット承認ボードへ転記しました");
            await loadOverview(false);
          } catch (err) {
            showToast(`転記エラー: ${err.message}`);
          } finally {
            promoteBtn.disabled = false;
          }
        }
      });
    }

    // メール通知関連イベント
    document.getElementById("btnJumpToMail").addEventListener("click", () => {
      document.getElementById("mailSection").scrollIntoView({ behavior: "smooth" });
    });

    const handleReadAllMails = async () => {
      try {
        const res = await apiFetch("./api/mail/read-all", { method: "POST" });
        showToast(`${res.marked_count ?? 0}件のメールを確認済みにしました`);
        await loadOverview(false);
      } catch (err) {
        showToast(`更新エラー: ${err.message}`);
      }
    };
    document.getElementById("btnBannerReadAll").addEventListener("click", handleReadAllMails);
    document.getElementById("btnReadAllMails").addEventListener("click", handleReadAllMails);

    document.getElementById("btnSyncMail").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        const res = await apiFetch("./api/mail/sync", { method: "POST" });
        showToast(res.message || "メールを確認しました");
        await loadOverview(false);
      } catch (err) {
        showToast(`メール同期エラー: ${err.message}`);
      } finally {
        btn.disabled = false;
      }
    });

    const openGmailGuide = () => document.getElementById("gmailGuideModal").showModal();
    document.getElementById("btnOpenGmailGuide").addEventListener("click", openGmailGuide);
    document.getElementById("btnOpenGmailGuideInline").addEventListener("click", openGmailGuide);

    document.querySelectorAll("[data-mail-filter]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("[data-mail-filter]").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        state.mailFilter = chip.dataset.mailFilter;
        if (state.overview) renderMailAlerts(state.overview);
      });
    });

    document.getElementById("mailAlertsList").addEventListener("click", async (e) => {
      const readBtn = e.target.closest("[data-toggle-mail-read]");
      if (readBtn) {
        const alertId = Number(readBtn.dataset.toggleMailRead);
        const nextRead = readBtn.dataset.nextRead === "true";
        readBtn.disabled = true;
        try {
          await apiFetch(`./api/mail/${alertId}/read`, {
            method: "PATCH",
            body: JSON.stringify({ is_read: nextRead }),
          });
          showToast(nextRead ? "メールを確認済みにしました" : "未確認に戻しました");
          await loadOverview(false);
        } catch (err) {
          showToast(`更新エラー: ${err.message}`);
        } finally {
          readBtn.disabled = false;
        }
        return;
      }

      const promoteBtn = e.target.closest("[data-promote-mail]");
      if (promoteBtn) {
        const alertId = Number(promoteBtn.dataset.promoteMail);
        promoteBtn.disabled = true;
        try {
          await apiFetch(`./api/mail/${alertId}/to-output`, { method: "POST" });
          showToast("アウトプット承認ボードへ転記しました");
          await loadOverview(false);
        } catch (err) {
          showToast(`転記エラー: ${err.message}`);
        } finally {
          promoteBtn.disabled = false;
        }
      }
    });

    document.getElementById("btnOpenOutputModal").addEventListener("click", () => {
      document.getElementById("outputForm").reset();
      document.getElementById("outputModal").showModal();
    });

    document.getElementById("btnOpenRunModal").addEventListener("click", () => {
      document.getElementById("runForm").reset();
      document.getElementById("runModal").showModal();
    });

    document.getElementById("agentSearch").addEventListener("input", (e) => {
      state.searchQuery = e.target.value;
      renderAgentsTable();
    });

    document.getElementById("statusFilter").addEventListener("change", (e) => {
      state.statusFilter = e.target.value;
      renderAgentsTable();
    });

    document.getElementById("locationFilter").addEventListener("change", (e) => {
      state.locationFilter = e.target.value;
      renderAgentsTable();
    });

    // KPI click interactions
    document.querySelectorAll(".kpi-card").forEach((card) => {
      card.addEventListener("click", () => {
        if (card.dataset.statusFilter) {
          const next = state.statusFilter === card.dataset.statusFilter ? "ALL" : card.dataset.statusFilter;
          state.statusFilter = next;
          document.getElementById("statusFilter").value = next;
          renderAgentsTable();
          document.getElementById("agentsSection").scrollIntoView({ behavior: "smooth" });
        } else if (card.dataset.scrollTarget) {
          const target = document.querySelector(card.dataset.scrollTarget);
          if (target) target.scrollIntoView({ behavior: "smooth" });
        }
      });
    });

    // Table row actions
    document.getElementById("agentsTableBody").addEventListener("click", (e) => {
      const editBtn = e.target.closest("[data-edit-agent]");
      if (editBtn) {
        openAgentEditModal(editBtn.dataset.editAgent);
        return;
      }
      const logBtn = e.target.closest("[data-quick-log]");
      if (logBtn) {
        document.getElementById("runForm").reset();
        document.getElementById("runAgentId").value = logBtn.dataset.quickLog;
        document.getElementById("runModal").showModal();
      }
    });

    // Review filter chips
    document.querySelectorAll("[data-review-filter]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("[data-review-filter]").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        state.reviewFilter = chip.dataset.reviewFilter;
        renderOutputsBoard();
      });
    });

    // Output review button select & save
    document.getElementById("outputsGrid").addEventListener("click", async (e) => {
      const revBtn = e.target.closest("[data-review-id]");
      if (revBtn) {
        const card = revBtn.closest(".output-card");
        card.querySelectorAll(".rev-btn").forEach((b) => b.classList.remove("is-selected"));
        revBtn.classList.add("is-selected");
        card.dataset.review = revBtn.dataset.val;
        return;
      }

      const saveBtn = e.target.closest("[data-save-review]");
      if (saveBtn) {
        const outputId = Number(saveBtn.dataset.saveReview);
        const card = saveBtn.closest(".output-card");
        const selected = card.querySelector(".rev-btn.is-selected");
        const reviewStatus = selected ? selected.dataset.val : "未確認";
        const memo = card.querySelector(`[data-memo-for="${outputId}"]`).value;

        saveBtn.disabled = true;
        try {
          await apiFetch(`./api/outputs/${outputId}/review`, {
            method: "PATCH",
            body: JSON.stringify({ review_status: reviewStatus, master_memo: memo }),
          });
          showToast(`「${reviewStatus}」とメモを保存しました`);
          await loadOverview(false);
        } catch (err) {
          showToast(`保存エラー: ${err.message}`);
        } finally {
          saveBtn.disabled = false;
        }
      }
    });

    // Form submits
    document.getElementById("outputForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("./api/outputs", {
          method: "POST",
          body: JSON.stringify({
            agent_id: document.getElementById("outAgentId").value,
            title: document.getElementById("outTitle").value.trim(),
            summary: document.getElementById("outSummary").value.trim(),
            link_url: document.getElementById("outLinkUrl").value.trim(),
          }),
        });
        document.getElementById("outputModal").close();
        showToast("アウトプットを登録しました");
        await loadOverview(false);
      } catch (err) {
        showToast(`登録エラー: ${err.message}`);
      }
    });

    document.getElementById("runForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("./api/runs", {
          method: "POST",
          body: JSON.stringify({
            agent_id: document.getElementById("runAgentId").value,
            status: document.getElementById("runStatus").value,
            summary: document.getElementById("runSummary").value.trim(),
            next_run_at: document.getElementById("runNextRun").value.trim(),
          }),
        });
        document.getElementById("runModal").close();
        showToast("実行ログを記録しました");
        await loadOverview(false);
      } catch (err) {
        showToast(`記録エラー: ${err.message}`);
      }
    });

    document.getElementById("agentEditForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const agentId = document.getElementById("editAgentId").value;
      try {
        await apiFetch(`./api/agents/${encodeURIComponent(agentId)}`, {
          method: "PATCH",
          body: JSON.stringify({
            status_override: document.getElementById("editStatusOverride").value,
            last_run_at: document.getElementById("editLastRunAt").value.trim(),
            next_run_at: document.getElementById("editNextRunAt").value.trim(),
            last_message: document.getElementById("editLastMessage").value.trim(),
          }),
        });
        document.getElementById("agentEditModal").close();
        showToast("エージェント情報を更新しました");
        await loadOverview(false);
      } catch (err) {
        showToast(`更新エラー: ${err.message}`);
      }
    });
  }

  // ---------- Init ----------
  setupDialogFallbacks();
  bindEvents();
  loadOverview(false);

  // 60秒ごとにバックグラウンド自動更新（モーダル表示中・入力フォーカス中はスキップ）
  setInterval(() => {
    const anyDialogOpen = Boolean(document.querySelector("dialog[open]"));
    const tag = (document.activeElement && document.activeElement.tagName || "").toUpperCase();
    const isTyping = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if (!anyDialogOpen && !isTyping && !document.hidden) {
      loadOverview(false);
    }
  }, 60000);
})();
