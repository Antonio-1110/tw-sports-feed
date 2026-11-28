(function ($) {
  $.fn.animateNumbers = function (stop, commas, duration, ease) {
    return this.each(function () {
      var $this = $(this);
      // null/空值不覆蓋畫面（即時 API 偶發缺欄位時避免刷成空白或 0）
      if (stop === null || stop === undefined || stop === "") return;
      var start = parseInt(String($this.text()).replace(/,/g, ""), 10);
      // 同步空窗常回 0：不要把已有比分刷掉
      if (stop === 0 && !isNaN(start) && start > 0) return;
      // LIVE 中比分不可倒退（防落後包把 29 刷回 24）
      var affixLive = document.getElementById("game-affix-score");
      if (affixLive && affixLive.getAttribute("data-status") === "pending" && !isNaN(start) && !isNaN(stop) && stop < start) return;
      commas = commas === undefined ? true : commas;
      // NaN 起點或非數字終點：直接寫入，避免 jQuery animate 從 NaN 跑出空白
      if (isNaN(stop) || isNaN(start)) {
        $this.text(stop);
        return;
      }
      $this.stop(true, true);
      $({ value: start }).animate(
        { value: stop },
        {
          duration: duration == undefined ? 1000 : duration,
          easing: ease == undefined ? "swing" : ease,
          step: function () {
            $this.text(Math.floor(this.value));
            if (commas) {
              $this.text(
                $this.text().replace(/(\d)(?=(\d\d\d)+(?!\d))/g, "$1,")
              );
            }
          },
          complete: function () {
            if (parseInt($this.text(), 10) !== stop) {
              $this.text(stop);
              if (commas) {
                $this.text(
                  $this.text().replace(/(\d)(?=(\d\d\d)+(?!\d))/g, "$1,")
                );
              }
            }
          },
        }
      );
    });
  };
})(jQuery);
window.displayGamesByMonth = function (str, o) {
  $(".time_row>button.active").removeClass("active");
  $(o).addClass("active");
  window.schedulefilter("month");
};
window.displayOnlyFuture = function (o) {
  if (o.checked) {
    $(".before-today").addClass("before-today-hidden");
  } else {
    $(".before-today").removeClass("before-today-hidden");
  }
};
window.displayRowCount = function (all, future) {
  if (all === undefined) {
    all = $(".matches .justify-content-center").length;
  }
  if (future === undefined) {
    future = $(".matches .is-future").length;
  }
  const pass = all - future;
  $(".future-count").html(future);
  $(".pass-count").html(pass);
  if (window.isUserClicked === undefined) {
    window.isUserClicked = false;
  }
  if (future == 0 && $('#is-future-tab').hasClass("active") && window.isUserClicked === false) {
    window.showPassed();
  }
};
window.showFuture = function (o) {
  window.isUserClicked = false;
  if (o !== undefined) {
    window.isUserClicked = true;
  }
  $('#is-future-tab').addClass("active");
  $('#is-passed-tab').removeClass("active");
  window.schedulefilter("passedOrFuture");
  $(".matches").css("flex-direction", "column");
}
window.showPassed = function (o) {
  window.isUserClicked = false;
  if (o !== undefined) {
    window.isUserClicked = true;
  }
  $('#is-future-tab').removeClass("active");
  $('#is-passed-tab').addClass("active");
  window.schedulefilter("passedOrFuture");
  $(".matches").css("flex-direction", "column-reverse");
}
window.schedulefilter = function (thisTimeChangeed) {
  const matchRow = $('#is-future-tab').hasClass("active") ? '.match_row.is-future' : '.match_row:not(.is-future)';
  const teamId = $("#team-name").val();
  let homeOrAway = "";
  if (teamId !== "") {
    $("#home-or-away").parent().removeClass("d-none");
    homeOrAway = $("#home-or-away").val();
  } else {
    $("#home-or-away").parent().addClass("d-none");
    $("#home-or-away").val("");
    homeOrAway = "";
  }
  const month = $(".month-btn.active").data("val");
  $(matchRow).css("display", "flex");
  if (teamId != "") {
    $(".match_row").css("display", "none");
    if (month == "all") {
      if (homeOrAway != "") {

        if (homeOrAway == "home") {
          $(matchRow + ".team-home-" + teamId).css("display", "flex");
          displayRowCount($(".matches .match_row.team-home-" + teamId).length, $(".matches .match_row.is-future.team-home-" + teamId).length);
        } else {
          $(matchRow + ".team-" + teamId + ":not(.team-home-" + teamId + ")").css("display", "flex");
          displayRowCount($(".matches .match_row.team-" + teamId + ":not(.team-home-" + teamId + ")").length, $(".matches .match_row.is-future.team-" + teamId + ":not(.team-home-" + teamId + ")").length);
        }
      } else {
        $(matchRow + ".team-" + teamId).css("display", "flex");
        displayRowCount($(".matches .match_row.team-" + teamId).length, $(".matches .match_row.is-future.team-" + teamId).length);
      }
    } else {
      if (homeOrAway != "") {
        if (homeOrAway == "home") {
          $(matchRow + ".d-" + month + ".team-home-" + teamId).css("display", "flex");
          displayRowCount($(".matches .match_row.d-" + month + ".team-home-" + teamId).length, $(".matches .match_row.is-future.d-" + month + ".team-home-" + teamId).length);
        } else {
          $(matchRow + ".d-" + month + ".team-" + teamId + ":not(.team-home-" + teamId + ")").css("display", "flex");
          displayRowCount($(".matches .match_row.d-" + month + ".team-" + teamId + ":not(.team-home-" + teamId + ")").length, $(".matches .match_row.is-future.d-" + month + ".team-" + teamId + ":not(.team-home-" + teamId + ")").length);
        }
      } else {
        $(matchRow + ".d-" + month + ".team-" + teamId).css("display", "flex");
        displayRowCount($(".matches .match_row.d-" + month + ".team-" + teamId).length, $(".matches .match_row.is-future.d-" + month + ".team-" + teamId).length);
      }
    }
  } else {
    $(".match_row").css("display", "none");
    if (month == "all") {
      $(matchRow).css("display", "flex");
      window.displayRowCount();
    } else {
      $(matchRow + ".d-" + month).css("display", "flex");
      displayRowCount($(".matches .match_row.d-" + month).length, $(".matches .match_row.is-future.d-" + month).length);
    }
  }
};
window.trackGame = function (gid, o) {
  window.track_btn = o;
  $("#hidden_iframe").attr("src", "/action/track_game.php?id=" + gid);
};
window.deleteTrackGame = function (uuid) {
  $("#hidden_iframe").attr("src", "/action/cancel_track_game.php?uuid=" + uuid);
};
window.deleteTrackGameAll = function () {
  $("#hidden_iframe").attr("src", "/action/cancel_track_game_all.php");
};
window.trackOk = function () {
  $(window.track_btn).tooltip("show");
};
window.cancelTrack = function (o) {
  window.singleRow = $(o);
  window.confirm(
    "確定要刪除" + window.singleRow.data("title") + "嗎？",
    function () {
      window.deleteTrackGame(window.singleRow.data("uuid"));
    }
  );
};
window.cancelTrackOk = function () {
  $("#confirm-modal").modal("hide");
  window.singleRow.parent().parent().remove();
};
window.cancelTrackAll = function (o) {
  window.confirm("確定要刪除所有追蹤賽事嗎？", function () {
    window.deleteTrackGameAll();
  });
};
window.cancelTrackAllOk = function () {
  $("#confirm-modal").modal("hide");
  $("#track_table>tbody").html("");
};
window.logoSpin = {
  status: false,
  start: function () {
    // jQueryRotate 可能尚未 async 載入完，不可擋 getBoxscore
    if (typeof $.fn.rotate !== "function") return;
    window.logoSpin.status = true;
    $("header .navbar-brand>img").rotate({
      angle: 0,
      animateTo: 360,
      easing: function (x, t, b, c, d) {
        // t: current time, b: begInnIng value, c: change In value, d: duration
        return c * (t / d) + b;
      },
      callback: function () {
        if (window.logoSpin.status === false) {
          $("#header .navbar-brand>img").rotate(0);
        } else {
          window.logoSpin.start();
        }
      },
    });
  },
  stop: function () {
    window.logoSpin.status = false;
  },
};
window.tabBoxScore = function () {
  window.setTimeout(function () {
    let away_tab = $("#tab-away-box>li>a.active").text().toLowerCase();
    let home_tab = $("#tab-home-box>li>a.active").text().toLowerCase();
    window.getBoxscore(window.gid, away_tab, home_tab);
  }, 200);
};
window.toggleTable = function (checked, table) {
  if (checked) {
    $(table + ' .advanced').css('display', '');
    $(table + ' .regular').css('display', 'none');
  } else {
    $(table + ' .advanced').css('display', 'none');
    $(table + ' .regular').css('display', '');
  }
  window.boxscoreScrollCtrl();
}
window.boxscoreFreezeCols = function (table) {
  const el = $(table).get(0);
  if (!el) return;
  const apply = function () {
    const ths = el.querySelectorAll("thead th");
    if (ths.length < 2) return;
    const w1 = ths[0].offsetWidth;
    const w2 = ths[1].offsetWidth;
    if (!w1 || !w2) return;
    const freeze2 = Math.max(w1 - 1, 0) + "px";
    const freeze3 = Math.max(w1 + w2 - 1, 0) + "px";
    el.style.setProperty("--freeze-2", freeze2);
    el.style.setProperty("--freeze-3", freeze3);
    const scroller = el.closest(".lock-table-scroll-match");
    if (scroller) {
      scroller.style.setProperty("--freeze-2", freeze2);
      scroller.style.setProperty("--freeze-3", freeze3);
    }
  };
  apply();
  window.requestAnimationFrame(function () {
    apply();
    window.boxscoreScrollCtrl();
  });
  window.setTimeout(function () {
    apply();
    window.boxscoreScrollCtrl();
  }, 50);
};
window.boxscoreScrollCtrl = function () {
  $(".boxscore-block").each(function () {
    const scroller = this.querySelector(".lock-table-scroll-match");
    if (!scroller) return;
    if (!scroller._boxscoreCtrlBound) {
      scroller._boxscoreCtrlBound = true;
      scroller.addEventListener("scroll", window.boxscoreScrollCtrl, { passive: true });
    }
    const overflow = scroller.scrollWidth - scroller.clientWidth > 4;
    const atStart = scroller.scrollLeft <= 4;
    const atEnd = scroller.scrollLeft >= scroller.scrollWidth - scroller.clientWidth - 4;
    const prev = this.querySelector(".boxscore-scroll-btn.prev");
    const next = this.querySelector(".boxscore-scroll-btn.next");
    if (prev) prev.classList.toggle("is-disabled", !overflow || atStart);
    if (next) next.classList.toggle("is-disabled", !overflow || atEnd);
  });
};
if (!window.boxscoreShotExpandBound) {
  window.boxscoreShotExpandBound = true;
  window.boxscoreShotExpand = function (on) {
    $("#boxscore").toggleClass("is-shot-expand", !!on);
    $('[data-filter="shot-expand"]').prop("checked", !!on);
    ["#home_table", "#away_table"].forEach(function (table) {
      if ($.fn.DataTable && $.fn.DataTable.isDataTable(table)) {
        const order = window.getBoxscoreOrder(table);
        $(table).DataTable().destroy();
        window.initBoxscoreTable(table, order);
      } else {
        window.boxscoreFreezeCols(table);
      }
    });
    toggleTable($("#away_table_adv").is(":checked"), "#away_table");
    toggleTable($("#home_table_adv").is(":checked"), "#home_table");
    window.boxscoreScrollCtrl();
  };
  $(document).on("change", '[data-filter="shot-expand"]', function () {
    window.boxscoreShotExpand(this.checked);
  });
}
if (!window.boxscoreCtrlBound) {
  window.boxscoreCtrlBound = true;
  $(document).on("click", ".boxscore-scroll-btn", function () {
    const block = this.closest(".boxscore-block");
    const scroller = block && block.querySelector(".lock-table-scroll-match");
    if (!scroller) return;
    const dir = this.classList.contains("prev") ? -1 : 1;
    const step = Math.max(Math.round(scroller.clientWidth * 0.55), 200);
    scroller.scrollBy({ left: dir * step, behavior: "smooth" });
  });
}
if (!window.boxscoreFreezeBound) {
  window.boxscoreFreezeBound = true;
  $(window).on("resize.boxscoreFreeze", function () {
    window.boxscoreFreezeCols("#home_table");
    window.boxscoreFreezeCols("#away_table");
  });
}
window.boxscoreDefaultOrder = [[1, "desc"]];
window.boxscoreDnpCol = function (table) {
  return $(table).find("thead th").length - 1;
};
window.boxscoreMinsSort = function (data) {
  const text = String(data).replace(/<[^>]+>/g, "").trim();
  if (text === "DNP" || text === "") return 0;
  const p = text.split(":");
  if (p.length >= 2) return (parseInt(p[0], 10) || 0) * 60 + (parseInt(p[1], 10) || 0);
  return parseFloat(text) || 0;
};
window.boxscoreShotPct = function (data) {
  const text = String(data == null ? "" : data).replace(/<[^>]+>/g, "").trim();
  const shot = text.match(/^(-?[\d.]+)-(-?[\d.]+)$/);
  if (shot) {
    const a = parseFloat(shot[2]);
    return a > 0 ? (parseFloat(shot[1]) * 100 / a) : 0;
  }
  const n = parseFloat(text);
  return isNaN(n) ? 0 : n;
};
window.getBoxscoreOrder = function (table) {
  try {
    // 尚未 init 時不可呼叫 .DataTable()（會用預設 order 背號 ASC 建表，蓋掉先發排序）
    if (!$.fn.DataTable || !$.fn.DataTable.isDataTable(table)) {
      return window.boxscoreDefaultOrder.slice();
    }
    const dnpCol = window.boxscoreDnpCol(table);
    const o = $(table).DataTable().order().filter(function (pair) {
      return pair[0] !== dnpCol;
    });
    return o.length ? o : window.boxscoreDefaultOrder.slice();
  } catch (e) {
    return window.boxscoreDefaultOrder.slice();
  }
};
window.initBoxscoreTable = function (table, order) {
  const dnpCol = window.boxscoreDnpCol(table);
  $(table).DataTable({
    order: order || window.boxscoreDefaultOrder,
    orderFixed: { pre: [[dnpCol, "asc"]] },
    orderMulti: false,
    paging: false,
    info: false,
    searching: false,
    autoWidth: false,
    dom: "t",
    columnDefs: [
      { targets: dnpCol, visible: false, searchable: false },
      { targets: 1, orderData: [1, 0] },
      {
        targets: 0,
        render: function (data, type) {
          if (type === "sort" || type === "type") {
            const n = parseInt(String(data).replace(/<[^>]+>/g, ""), 10);
            return isNaN(n) ? 999 : n;
          }
          return data;
        }
      },
      {
        targets: 3,
        render: function (data, type) {
          if (type === "sort" || type === "type") {
            return window.boxscoreMinsSort(data);
          }
          return data;
        }
      },
      {
        targets: ".shot-combo",
        render: function (data, type) {
          if (type === "sort" || type === "type") {
            return window.boxscoreShotPct(data);
          }
          return data;
        }
      }
    ]
  });
  window.boxscoreFreezeCols(table);
  $(table).off("draw.dt.freeze").on("draw.dt.freeze", function () {
    window.boxscoreFreezeCols(table);
  });
};
window.boxscoreShotCells = function (combo, made, att, pct) {
  const empty = function (n) { return n === undefined || n === null || n === ""; };
  if (!empty(combo) && String(combo).indexOf("-") >= 0 && (empty(made) || empty(att))) {
    const p = String(combo).split("-");
    if (empty(made)) made = p[0];
    if (empty(att)) att = p.slice(1).join("-");
  } else if (empty(combo) && !empty(made) && !empty(att)) {
    combo = made + "-" + att;
  }
  const v = function (n) { return empty(n) ? "" : n; };
  const order = empty(pct) ? window.boxscoreShotPct(v(combo) || (v(made) + "-" + v(att))) : pct;
  return `<td class="regular stat-shot shot-combo" data-order="${order}">${v(combo)}</td>
              <td class="regular shot-split">${v(made)}</td>
              <td class="regular shot-split">${v(att)}</td>`;
};
window.boxscoreNz = function (n) {
  return n === null || n === undefined || n === "null" ? "" : n;
};
window.boxscorePlayerRow = function (player) {
  const nz = window.boxscoreNz;
  const isDnp = player.mins === "DNP";
  return `<tr class="${isDnp ? "dnp" : ""}">
              <td>${nz(player.jersey)}</td>
              <td>${nz(player.starter)}</td>
              <td>
                <a href="/player/${player.random_id}" target="_blank">${nz(player.name_alt)}</a>
              </td>
              <td>${nz(player.mins)}</td>
              <td class="regular stat-core stat-group">${nz(player.points)}</td>
              ${window.boxscoreShotCells(player.two_m_two, player.two_m, player.two, player.twop)}
              <td class="regular percent">${nz(player.twop)}</td>
              ${window.boxscoreShotCells(player.trey_m_trey, player.trey_m, player.trey, player.treyp)}
              <td class="regular percent">${nz(player.treyp)}</td>
              ${window.boxscoreShotCells(player.ft_m_ft, player.ft_m, player.ft, player.ftp)}
              <td class="regular percent">${nz(player.ftp)}</td>
              <td class="regular stat-core stat-group">${nz(player.reb)}</td>
              <td class="regular">${nz(player.reb_o)}</td>
              <td class="regular">${nz(player.reb_d)}</td>
              <td class="regular stat-core stat-group">${nz(player.ast)}</td>
              <td class="regular stat-core stat-group">${nz(player.stl)}</td>
              <td class="regular stat-core stat-group stat-group-end">${nz(player.blk)}</td>
              <td class="regular">${nz(player.turnover)}</td>
              <td class="regular">${nz(player.pfoul)}</td>
              <td class="regular">${nz(player.eff)}</td>
              <td class="regular">${nz(player.positive)}</td>
              <td class="dnp-flag">${isDnp ? 1 : 0}</td>
            </tr>`;
};
window.markGameComplete = function () {
  const affix = document.getElementById("game-affix-score");
  if (affix) {
    affix.setAttribute("data-status", "complete");
    const period = affix.querySelector(".period");
    if (period) period.textContent = "Final";
    const state = affix.querySelector(".state");
    if (state) {
      state.textContent = "已完賽";
      state.classList.remove("is-live");
    }
  }
  $("#game-scoreboard .badge.badge-danger").removeClass("badge-danger").addClass("badge-secondary").text("已完賽");
  if (window._gamePollTimer) {
    clearInterval(window._gamePollTimer);
    window._gamePollTimer = null;
  }
  if (window._boxscoreGapRetry) {
    clearTimeout(window._boxscoreGapRetry);
    window._boxscoreGapRetry = null;
  }
};
window.getBoxscore = function (gid, away_tab, home_tab) {
  window.logoSpin.start();
  // 第一次有資料前：強制先發 desc（GS 〇 在前）；之後才保留使用者點的排序
  const firstPaintOrder = function (table) {
    const rows = $(table + " tbody tr").filter(function () {
      return !$(this).hasClass("dataTables_empty") && $(this).children("td").length > 1;
    }).length;
    return rows === 0 ? window.boxscoreDefaultOrder.slice() : window.getBoxscoreOrder(table);
  };
  let home_table_order = firstPaintOrder("#home_table");
  let away_table_order = firstPaintOrder("#away_table");
  let home = "";
  let away = "";
  $("#home_table,#away_table").css("opacity", "0.75");
  // 序號鎖：忽略過期回應，避免輪詢空窗把好資料蓋掉
  window._boxscoreSeq = (window._boxscoreSeq || 0) + 1;
  const seq = window._boxscoreSeq;
  const done = function () {
    $("#home_table,#away_table").css("opacity", "1");
    window.logoSpin.stop();
  };
  $.getJSON(
    "/api/boxscore.preciser.php?id=" +
    gid +
    "&away_tab=" +
    away_tab +
    "&home_tab=" +
    home_tab,
    function (response) {
      if (seq !== window._boxscoreSeq) return;
      if (!response || !response.data) {
        done();
        return;
      }
      const d = response.data;
      // 同步空窗：TOTALS null/空 → 整段不刷；球員空 → 只更新比分/節次，表格留上一幀並短重試
      const affix = document.getElementById("game-affix-score");
      const status = affix ? (affix.getAttribute("data-status") || "") : "";
      const totalOk = function (t) {
        if (!t || t.points === null || t.points === undefined || t.points === "") return false;
        const curH = parseInt(String($(".score_home").first().text() || "").replace(/,/g, ""), 10);
        const curA = parseInt(String($(".score_away").first().text() || "").replace(/,/g, ""), 10);
        // 空窗常回 0：畫面上已有比分時不要當成有效 TOTALS
        if (Number(t.points) === 0) {
          if ((!isNaN(curH) && curH > 0) || (!isNaN(curA) && curA > 0)) return false;
        }
        return true;
      };
      // LIVE：總分倒退的整包丟掉（落後同步）
      if (status === "pending") {
        const curH = parseInt(String($(".score_home").first().text() || "").replace(/,/g, ""), 10);
        const curA = parseInt(String($(".score_away").first().text() || "").replace(/,/g, ""), 10);
        const newH = Number(d.score_home);
        const newA = Number(d.score_away);
        if ((!isNaN(curH) && !isNaN(newH) && newH < curH) || (!isNaN(curA) && !isNaN(newA) && newA < curA)) {
          done();
          return;
        }
      }
      const playersOk = Array.isArray(d.home) && Array.isArray(d.away) &&
        (status === "not started" || (d.home.length > 0 && d.away.length > 0));
      if (!totalOk(d.home_total) || !totalOk(d.away_total)) {
        done();
        // 完賽後仍可能短暫空窗：多試幾次再標完賽停輪詢
        if ((status === "pending" || d.match_status === "complete") && !window._boxscoreGapRetry) {
          window._boxscoreGapRetryCount = (window._boxscoreGapRetryCount || 0) + 1;
          if (d.match_status === "complete" && window._boxscoreGapRetryCount >= 8) {
            window.markGameComplete();
            return;
          }
          window._boxscoreGapRetry = setTimeout(function () {
            window._boxscoreGapRetry = null;
            window.tabBoxScore();
          }, 2500);
        }
        return;
      }
      const paintQuarter = function (sel, val) {
        // null = 未開打：只清掉空白/0；有實際分數就保留（防同步空窗刷掉）
        if (val === null || val === undefined || val === "") {
          const cur = String($(sel).text() || "").trim();
          if (cur === "" || cur === "0" || cur === "-") $(sel).text("");
          return;
        }
        if (val === "-") {
          $(sel).text("-");
          return;
        }
        $(sel).animateNumbers(val);
      };
      paintQuarter("#q1_home", d.q1_home);
      paintQuarter("#q1_away", d.q1_away);
      paintQuarter("#q2_home", d.q2_home);
      paintQuarter("#q2_away", d.q2_away);
      paintQuarter("#q3_home", d.q3_home);
      paintQuarter("#q3_away", d.q3_away);
      paintQuarter("#q4_home", d.q4_home);
      paintQuarter("#q4_away", d.q4_away);
      paintQuarter("#ot1_home", d.ot1_home);
      paintQuarter("#ot1_away", d.ot1_away);
      paintQuarter("#ot2_home", d.ot2_home);
      paintQuarter("#ot2_away", d.ot2_away);
      if (d.adv_flag === 1) {
        $(".if-adv-true").css("display", "inline-block");
      } else {
        $(".if-adv-true").css("display", "none");
      }
      $(".score_home").animateNumbers(d.score_home);
      $(".score_away").animateNumbers(d.score_away);
      window.gameAffixPeriod(d);
      if (!playersOk) {
        done();
        // LIVE 球員陣列空窗：2.5 秒重試，避免卡在 No data available 等到 45s
        if (status === "pending" && !window._boxscoreGapRetry) {
          window._boxscoreGapRetry = setTimeout(function () {
            window._boxscoreGapRetry = null;
            window.tabBoxScore();
          }, 2500);
        }
        return;
      }
      if (window._boxscoreGapRetry) {
        clearTimeout(window._boxscoreGapRetry);
        window._boxscoreGapRetry = null;
      }

      const nz = window.boxscoreNz;
      $.each(d.home, function (key, player) {
        home += window.boxscorePlayerRow(player);
      });
      let replaceT = document.querySelector("#home_table>tbody");
      let tmpT = document.createElement("tbody");
      tmpT.insertAdjacentHTML("afterbegin", home);
      if ($.fn.DataTable && $.fn.DataTable.isDataTable("#home_table")) $("#home_table").DataTable().destroy();
      document.querySelector("#home_table").replaceChild(tmpT, replaceT);
      window.initBoxscoreTable("#home_table", home_table_order);
      let ht = d.home_total;
      let home_total = `<td></td>
                    <td></td>
                    <td>TOTALS</td>
                    <td>${nz(ht.mins)}</td>
                    <td class="regular stat-core stat-group">${nz(ht.points)}</td>
                    ${window.boxscoreShotCells(null, ht.two_m, ht.two, ht.twop)}
                    <td class="regular percent">${nz(ht.twop)}</td>
                    ${window.boxscoreShotCells(null, ht.trey_m, ht.trey, ht.treyp)}
                    <td class="regular percent">${nz(ht.treyp)}</td>
                    ${window.boxscoreShotCells(null, ht.ft_m, ht.ft, ht.ftp)}
                    <td class="regular percent">${nz(ht.ftp)}</td>
                    <td class="regular stat-core stat-group">${nz(ht.reb)}</td>
                    <td class="regular">${nz(ht.reb_o)}</td>
                    <td class="regular">${nz(ht.reb_d)}</td>
                    <td class="regular stat-core stat-group">${nz(ht.ast)}</td>
                    <td class="regular stat-core stat-group">${nz(ht.stl)}</td>
                    <td class="regular stat-core stat-group stat-group-end">${nz(ht.blk)}</td>
                    <td class="regular">${nz(ht.turnover)}</td>
                    <td class="regular">${nz(ht.pfoul)}</td>
                    <td class="regular"></td>
                    <td class="regular"></td>
                    <td class="dnp-flag">0</td>
                    `;
                    /*
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced pie" style="display:none"></td>
                    */
      replaceT = document.querySelector("#home_table>tfoot>tr:last-child");
      tmpT = document.createElement("tr");
      tmpT.insertAdjacentHTML("afterbegin", home_total);
      document.querySelector("#home_table>tfoot").replaceChild(tmpT, replaceT);
      $.each(d.away, function (key, player) {
        away += window.boxscorePlayerRow(player);
      });
      replaceT = document.querySelector("#away_table>tbody");
      tmpT = document.createElement("tbody");
      tmpT.insertAdjacentHTML("afterbegin", away);
      if ($.fn.DataTable && $.fn.DataTable.isDataTable("#away_table")) $("#away_table").DataTable().destroy();
      document.querySelector("#away_table").replaceChild(tmpT, replaceT);
      window.initBoxscoreTable("#away_table", away_table_order);
      let at = d.away_total;
      let away_total = `<td></td>
                    <td></td>
                    <td>TOTALS</td>
                    <td>${nz(at.mins)}</td>
                    <td class="regular stat-core stat-group">${nz(at.points)}</td>
                    ${window.boxscoreShotCells(null, at.two_m, at.two, at.twop)}
                    <td class="regular percent">${nz(at.twop)}</td>
                    ${window.boxscoreShotCells(null, at.trey_m, at.trey, at.treyp)}
                    <td class="regular percent">${nz(at.treyp)}</td>
                    ${window.boxscoreShotCells(null, at.ft_m, at.ft, at.ftp)}
                    <td class="regular percent">${nz(at.ftp)}</td>
                    <td class="regular stat-core stat-group">${nz(at.reb)}</td>
                    <td class="regular">${nz(at.reb_o)}</td>
                    <td class="regular">${nz(at.reb_d)}</td>
                    <td class="regular stat-core stat-group">${nz(at.ast)}</td>
                    <td class="regular stat-core stat-group">${nz(at.stl)}</td>
                    <td class="regular stat-core stat-group stat-group-end">${nz(at.blk)}</td>
                    <td class="regular">${nz(at.turnover)}</td>
                    <td class="regular">${nz(at.pfoul)}</td>
                    <td class="regular"></td>
                    <td class="regular"></td>
                    <td class="dnp-flag">0</td>`;
                    /*
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced" style="display:none"></td>
                    <td class="advanced pie" style="display:none"></td>
                    */
      replaceT = document.querySelector("#away_table>tfoot>tr:last-child");
      tmpT = document.createElement("tr");
      tmpT.insertAdjacentHTML("afterbegin", away_total);
      document.querySelector("#away_table>tfoot").replaceChild(tmpT, replaceT);
      window.boxscoreFreezeCols("#home_table");
      window.boxscoreFreezeCols("#away_table");
      toggleTable($("#away_table_adv").is(":checked"), '#away_table');
      toggleTable($("#home_table_adv").is(":checked"), '#home_table');
      window.gameAffixKings(away_tab, home_tab, d.home, d.away);
      window._boxscoreGapRetryCount = 0;
      if (d.match_status === "complete") window.markGameComplete();
      done();
    }
  ).fail(function () {
    if (seq !== window._boxscoreSeq) return;
    done();
  });
};
window.getPlayByPlay = function (uuid) {
  window.logoSpin.start();
  $.getJSON("/api/playbyplay.php?uuid=" + uuid, function (response) {
    $("#pbplay_all>div.table-responsive-lg").html(response.data);
    window.logoSpin.stop();
    window.sortAsc = "asc";
    sortPlayByPlay("desc");
    if (typeof (window.findText)=="function"){
      window.findText();
    }
  });
};
window.showPlayByPlay = function (quarter) {
  if (typeof (window.findText) == "function" && $("#pbp-search").val() != "") {
    window.findText();
  }else{
    if (
      quarter == "Q1" ||
      quarter == "Q2" ||
      quarter == "Q3" ||
      quarter == "Q4" ||
      quarter == "OT1" ||
      quarter == "OT2"
    ) {
      $(".Q1-tr,.Q2-tr,.Q3-tr,.Q4-tr,.OT1-tr,.OT2-tr,.all-tr").css("display", "none");
      $("." + quarter + "-tr").css("display", "table-row");
    } else {
      $(".Q1-tr,.Q2-tr,.Q3-tr,.Q4-tr,.OT1-tr,.OT2-tr,.all-tr").css("display", "table-row");
    }
  }
};
window.sortPlayByPlay = function (sort) {
  if (window.sortAsc != sort) {
    $("table.pbplay tbody").each(function (elem, index) {
      var arr = $.makeArray($("tr", this).detach());
      arr.reverse();
      $(this).append(arr);
    });
    window.sortAsc = sort;
  }
};
window.gameAffixKings = function (awayTab, homeTab, home, away) {
  const bar = document.getElementById("game-affix-score");
  if (!bar) return;
  const wrap = bar.querySelector(".game-affix-kings");
  const list = bar.querySelector(".game-affix-kings .k-list");
  if (!wrap || !list) return;
  const status = bar.getAttribute("data-status") || "";
  if (status === "not started") return;
  const isTotal = (!awayTab || awayTab === "total") && (!homeTab || homeTab === "total");
  if (!isTotal) {
    if (window._affixKingsFetching) return;
    window._affixKingsFetching = true;
    $.getJSON("/api/boxscore.preciser.php?id=" + window.gid + "&away_tab=total&home_tab=total", function (r) {
      window._affixKingsFetching = false;
      if (r && r.data) window.gameAffixKings("total", "total", r.data.home, r.data.away);
    }).fail(function () {
      window._affixKingsFetching = false;
    });
    return;
  }
  const esc = function (s) {
    return String(s || "").replace(/[&<>"']/g, function (c) {
      return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c];
    });
  };
  const players = [];
  (away || []).forEach(function (p) {
    if (p && p.mins !== "DNP") players.push({ p: p, side: "away" });
  });
  (home || []).forEach(function (p) {
    if (p && p.mins !== "DNP") players.push({ p: p, side: "home" });
  });
  const pick = function (key) {
    let bestN = 0;
    for (let i = 0; i < players.length; i++) {
      const n = parseFloat(players[i].p[key]) || 0;
      if (n > bestN) bestN = n;
    }
    if (bestN <= 0) return null;
    const ties = [];
    for (let i = 0; i < players.length; i++) {
      const n = parseFloat(players[i].p[key]) || 0;
      if (n === bestN) ties.push(players[i]);
    }
    return { n: bestN, ties: ties };
  };
  const stats = [
    { key: "points", en: "PTS" },
    { key: "reb", en: "REB" },
    { key: "ast", en: "AST" }
  ];
  let html = "";
  for (let i = 0; i < stats.length; i++) {
    const best = pick(stats[i].key);
    if (!best) continue;
    let names = "";
    for (let j = 0; j < best.ties.length; j++) {
      const item = best.ties[j];
      const name = esc(item.p.name_alt || item.p.name);
      const href = item.p.random_id ? "/player/" + encodeURIComponent(item.p.random_id) : "";
      const sideCls = item.side === "home" ? " king-home" : " king-away";
      names += href
        ? '<a class="k-name' + sideCls + '" href="' + href + '">' + name + "</a>"
        : '<span class="k-name' + sideCls + '">' + name + "</span>";
    }
    // 色條在每個名字前方（各隊各色）；多人同分時名字直向堆疊
    const tieClass = best.ties.length > 1 ? " is-tie" : "";
    html += '<span class="king"><span class="k-en">' + stats[i].en + '</span><span class="k-names' + tieClass + '">' + names + '</span><span class="k-val">' + best.n + "</span></span>";
  }
  list.innerHTML = html;
  wrap.hidden = html === "";
};
window.gameAffixPeriod = function (data) {
  const bar = document.getElementById("game-affix-score");
  if (!bar) return;
  const status = bar.getAttribute("data-status") || "";
  const el = bar.querySelector(".period");
  if (!el) return;
  if (status === "complete") {
    el.textContent = "Final";
    return;
  }
  if (status === "not started") {
    el.textContent = "UPCOMING";
    return;
  }
  // 空白 / null / "-" = 未開打；0 仍算已開打
  const played = function (t) {
    if (t === null || t === undefined) return false;
    t = String(t).trim();
    return t !== "" && t !== "-";
  };
  const keys = [
    ["q1_away", "q1_home", "Q1"],
    ["q2_away", "q2_home", "Q2"],
    ["q3_away", "q3_home", "Q3"],
    ["q4_away", "q4_home", "Q4"],
    ["ot1_away", "ot1_home", "OT"],
    ["ot2_away", "ot2_home", "OT2"]
  ];
  let last = "";
  if (data) {
    for (let i = 0; i < keys.length; i++) {
      if (played(data[keys[i][0]]) || played(data[keys[i][1]])) last = keys[i][2];
    }
  }
  // API 同步空窗：改讀畫面上已有的節次分
  if (!last) {
    const ids = ["q1", "q2", "q3", "q4", "ot1", "ot2"];
    const labels = ["Q1", "Q2", "Q3", "Q4", "OT", "OT2"];
    for (let i = 0; i < ids.length; i++) {
      const a = ($("#" + ids[i] + "_away").text() || "").trim();
      const h = ($("#" + ids[i] + "_home").text() || "").trim();
      if (played(a) || played(h)) last = labels[i];
    }
  }
  if (!last) return;
  // LIVE 節次只進不退（同步重建時可能短暫只回傳 Q1，會把 Q3 蓋掉）
  const order = { Q1: 1, Q2: 2, Q3: 3, Q4: 4, OT: 5, OT2: 6 };
  const cur = String(el.textContent || "").trim();
  if (order[cur] && order[last] < order[cur]) return;
  el.textContent = last;
};
window.gameAffixScoreInit = function () {
  const bar = document.getElementById("game-affix-score");
  if (!bar) return;
  const footer = document.querySelector("footer.bg_footer") || document.querySelector("footer");
  if (bar.parentNode !== document.body) document.body.appendChild(bar);
  let spacer = document.getElementById("game-affix-spacer");
  if (!spacer && footer && footer.parentNode) {
    spacer = document.createElement("div");
    spacer.id = "game-affix-spacer";
    footer.parentNode.insertBefore(spacer, footer);
  }
  let ticking = false;
  const apply = function () {
    ticking = false;
    if (window.innerWidth < 992) {
      bar.style.bottom = "";
      if (spacer) spacer.style.height = "";
      return;
    }
    const barH = bar.offsetHeight || 52;
    if (spacer) spacer.style.height = barH + "px";
    let bottom = 0;
    if (footer) {
      bottom = Math.max(0, window.innerHeight - footer.getBoundingClientRect().top);
    }
    bar.style.bottom = bottom + "px";
  };
  const onMove = function () {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(apply);
    }
  };
  window.addEventListener("scroll", onMove, { passive: true });
  window.addEventListener("resize", onMove);
  apply();
};
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", window.gameAffixScoreInit);
} else {
  window.gameAffixScoreInit();
}
