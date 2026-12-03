(function () {
    "use strict";

    const state = {
        dataset: null,
        runs: [],
        currentRun: null,
        predictRun: null,
        history: [],
        appInfo: null,
        busy: false,
    };

    const $ = (selector, root) => (root || document).querySelector(selector);
    const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));

    let idCounter = 0;
    const pendingCalls = new Map();
    const pendingPicks = new Map();
    const pendingSaves = new Map();

    function nextId(prefix) {
        idCounter += 1;
        return prefix + idCounter;
    }

    function bridgeMissing() {
        return typeof Android === "undefined" || !Android;
    }

    function call(method, args) {
        return new Promise((resolve, reject) => {
            if (bridgeMissing()) {
                reject(new Error("Android köprüsü bulunamadı"));
                return;
            }
            const id = nextId("c");
            pendingCalls.set(id, { resolve, reject });
            try {
                Android.invoke(id, method, JSON.stringify(args || {}));
            } catch (error) {
                pendingCalls.delete(id);
                reject(error);
            }
        });
    }

    window.__pyResult = function (id, json) {
        const pending = pendingCalls.get(id);
        if (!pending) {
            return;
        }
        pendingCalls.delete(id);
        let payload;
        try {
            payload = JSON.parse(json);
        } catch (error) {
            pending.reject(new Error("Python yanıtı okunamadı"));
            return;
        }
        if (payload && payload.ok) {
            pending.resolve(payload.data);
        } else {
            const message = (payload && payload.error) || "Bilinmeyen hata";
            const error = new Error(message);
            error.trace = payload && payload.trace;
            pending.reject(error);
        }
    };

    function pickFile(kind) {
        return new Promise((resolve) => {
            if (bridgeMissing()) {
                resolve(null);
                return;
            }
            const id = nextId("p");
            pendingPicks.set(id, resolve);
            Android.pickFile(id, kind);
        });
    }

    window.__filePicked = function (id, path, name) {
        const resolve = pendingPicks.get(id);
        if (!resolve) {
            return;
        }
        pendingPicks.delete(id);
        resolve(path ? { path: path, name: name || "dosya" } : null);
    };

    function saveFile(path, name) {
        return new Promise((resolve) => {
            if (bridgeMissing()) {
                resolve({ ok: false, message: "Köprü yok" });
                return;
            }
            const id = nextId("s");
            pendingSaves.set(id, resolve);
            Android.saveFile(id, path, name);
        });
    }

    window.__fileSaved = function (id, ok, message) {
        const resolve = pendingSaves.get(id);
        if (!resolve) {
            return;
        }
        pendingSaves.delete(id);
        resolve({ ok: !!ok, message: message || "" });
    };

    function toast(message, bad) {
        const element = $("#toast");
        element.textContent = message;
        element.classList.toggle("bad", !!bad);
        element.classList.add("show");
        window.clearTimeout(toast._timer);
        toast._timer = window.setTimeout(() => element.classList.remove("show"), 3200);
    }

    function escapeHtml(value) {
        return String(value == null ? "" : value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatNumber(value, digits) {
        if (value === null || value === undefined || Number.isNaN(Number(value))) {
            return "—";
        }
        const number = Number(value);
        if (!Number.isFinite(number)) {
            return "—";
        }
        const precision = digits === undefined ? 4 : digits;
        return number.toFixed(precision);
    }

    function formatPercent(value) {
        if (value === null || value === undefined || !Number.isFinite(Number(value))) {
            return "—";
        }
        return (Number(value) * 100).toFixed(1) + "%";
    }

    function formatDate(value) {
        if (!value) {
            return "—";
        }
        try {
            return new Date(value).toLocaleString("tr-TR", {
                day: "2-digit", month: "2-digit", year: "numeric",
                hour: "2-digit", minute: "2-digit",
            });
        } catch (error) {
            return value;
        }
    }

    function setStatus(text, kind) {
        const status = $("#engineStatus");
        status.classList.remove("ok", "err");
        if (kind) {
            status.classList.add(kind);
        }
        $("#engineStatusText").textContent = text;
    }

    function showTab(name) {
        $$(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === name));
        $$(".panel").forEach((panel) => panel.classList.toggle("active", panel.id === "panel-" + name));
        if (name === "runs") {
            refreshRuns();
        }
        if (name === "predict") {
            refreshPredictModels();
        }
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function bindTabs() {
        $$(".tab").forEach((tab) => {
            tab.addEventListener("click", () => showTab(tab.dataset.tab));
        });
        $$("[data-goto]").forEach((button) => {
            button.addEventListener("click", () => showTab(button.dataset.goto));
        });
    }

    function renderData(info) {
        const dataset = state.dataset;
        $("#fileLine").textContent = info.name + " · " + info.row_count + " satır · " + info.column_count + " kolon";
        $("#fileLine").classList.add("ready");
        $("#dataCard").classList.remove("hidden");
        $("#trainEmpty").classList.add("hidden");
        $("#trainBody").classList.remove("hidden");
        $("#dataBadge").textContent = info.row_count + " × " + info.column_count;
        $("#trainDataBadge").textContent = info.name;

        const chips = [
            ["Satır", info.row_count],
            ["Kolon", info.column_count],
            ["Ayraç", info.delimiter === "\t" ? "sekme" : info.delimiter],
        ];
        const numeric = info.columns.filter((column) => column.type === "sayisal").length;
        const categorical = info.columns.filter((column) => column.type === "kategorik").length;
        chips.push(["Sayısal", numeric]);
        chips.push(["Kategorik", categorical]);
        $("#dataChips").innerHTML = chips.map(([label, value]) =>
            '<span class="chip">' + escapeHtml(label) + " <b>" + escapeHtml(value) + "</b></span>"
        ).join("");

        const select = $("#targetSelect");
        select.innerHTML = info.columns.map((column) =>
            '<option value="' + escapeHtml(column.name) + '">' + escapeHtml(column.name) +
            " · " + escapeHtml(column.type) + "</option>"
        ).join("");
        if (info.suggested_target) {
            select.value = info.suggested_target;
        }
        syncTaskFromTarget();

        const preview = $("#previewTable");
        const header = "<thead><tr>" + info.columns.map((column) =>
            "<th>" + escapeHtml(column.name) + "</th>"
        ).join("") + "</tr></thead>";
        const rows = (info.preview || []).map((row) =>
            "<tr>" + info.columns.map((column) => {
                const value = row[column.name];
                const numeric = column.type === "sayisal";
                return '<td class="' + (numeric ? "num" : "") + '">' + escapeHtml(value) + "</td>";
            }).join("") + "</tr>"
        ).join("");
        preview.innerHTML = header + "<tbody>" + rows + "</tbody>";

        if (info.warnings && info.warnings.length) {
            info.warnings.forEach((warning) => toast(warning, true));
        }
    }

    function syncTaskFromTarget() {
        if (!state.dataset) {
            return;
        }
        const target = $("#targetSelect").value;
        const column = state.dataset.columns.find((item) => item.name === target);
        if (!column) {
            return;
        }
        const select = $("#taskSelect");
        if (select.value === "auto" || !select.dataset.touched) {
            select.value = column.type === "sayisal" ? "regression" : "classification";
        }
    }

    async function loadCsv(picked) {
        $("#fileLine").textContent = picked.name + " · okunuyor…";
        $("#fileLine").classList.remove("ready");
        try {
            const info = await call("inspect_csv", { path: picked.path });
            state.dataset = Object.assign({}, info, { path: picked.path });
            renderData(info);
            toast("CSV hazır: " + info.row_count + " satır");
        } catch (error) {
            $("#fileLine").textContent = picked.name + " · okunamadı";
            toast(error.message, true);
        }
    }

    function collectParams() {
        const params = {};
        const add = (key, selector, transform) => {
            const raw = $(selector).value;
            if (raw === "") {
                return;
            }
            const value = Number(raw);
            if (Number.isFinite(value)) {
                params[key] = transform ? transform(value) : value;
            }
        };
        add("max_depth", "#pMaxDepth");
        add("eta", "#pEta");
        add("subsample", "#pSubsample");
        add("colsample_bytree", "#pColsample");
        add("min_child_weight", "#pMinChild");
        add("gamma", "#pGamma");
        add("reg_alpha", "#pAlpha");
        add("reg_lambda", "#pLambda");
        add("nthread", "#threads");
        return params;
    }

    function startTimer() {
        const started = Date.now();
        const element = $("#trainTimer");
        element.textContent = "0 sn";
        window.clearInterval(startTimer._timer);
        startTimer._timer = window.setInterval(() => {
            const seconds = Math.floor((Date.now() - started) / 1000);
            element.textContent = seconds + " sn";
        }, 1000);
    }

    function stopTimer() {
        window.clearInterval(startTimer._timer);
    }

    async function trainModel() {
        if (!state.dataset || state.busy) {
            return;
        }
        const optimize = $("#optimize").checked;
        const timeoutValue = Number($("#timeout").value || 0);
        const payload = {
            path: state.dataset.path,
            target: $("#targetSelect").value,
            task: $("#taskSelect").value === "auto" ? null : $("#taskSelect").value,
            test_size: Number($("#testSize").value || 20) / 100,
            val_size: Number($("#valSize").value || 15) / 100,
            seed: Number($("#seed").value || 42),
            max_rows: Number($("#maxRows").value || 50000),
            max_features: Number($("#maxFeatures").value || 300),
            max_categories: Number($("#maxCategories").value || 20),
            name: $("#runName").value.trim(),
            notes: $("#runNotes").value.trim(),
            params: collectParams(),
            optimize: optimize,
            n_trials: Number($("#trials").value || 20),
            timeout: timeoutValue > 0 ? timeoutValue : null,
            num_boost_round: Number($("#rounds").value || 300),
            early_stopping_rounds: Number($("#earlyStop").value || 0),
        };
        state.busy = true;
        $("#trainBtn").disabled = true;
        $("#trainResult").classList.add("hidden");
        $("#trainProgress").classList.remove("hidden");
        $("#progressTitle").textContent = optimize ? "Optuna arıyor…" : "Eğitim sürüyor…";
        $("#progressSub").textContent = optimize
            ? "Hiperparametre denemeleri ve XGBoost eğitimi cihazda çalışıyor."
            : "XGBoost ağaçları cihazda oluşturuluyor.";
        startTimer();
        try {
            const run = await call("train", payload);
            state.currentRun = run;
            renderResult(run);
            await refreshRuns();
            toast("Eğitim tamamlandı · " + formatNumber(run.train_seconds, 1) + " sn");
        } catch (error) {
            console.error(error);
            toast(error.message, true);
        } finally {
            state.busy = false;
            $("#trainBtn").disabled = false;
            $("#trainProgress").classList.add("hidden");
            stopTimer();
        }
    }

    function metricCard(label, value, good) {
        return '<div class="metric' + (good ? " good" : "") + '"><span>' + escapeHtml(label) +
            "</span><b>" + escapeHtml(value) + "</b></div>";
    }

    function renderResult(run) {
        $("#trainResult").classList.remove("hidden");
        const task = run.task;
        const metrics = run.metrics || {};
        let cards = [];
        if (task === "regression") {
            cards = [
                metricCard("RMSE", formatNumber(metrics.rmse)),
                metricCard("MAE", formatNumber(metrics.mae)),
                metricCard("R²", formatNumber(metrics.r2)),
                metricCard("MAPE", metrics.mape == null ? "—" : formatNumber(metrics.mape, 1) + "%"),
            ];
        } else {
            cards = [
                metricCard("Doğruluk", formatPercent(metrics.accuracy), metrics.accuracy >= 0.8),
                metricCard("F1 (makro)", formatNumber(metrics.f1_macro)),
                metricCard("AUC", metrics.auc == null ? "—" : formatNumber(metrics.auc)),
                metricCard("Kesinlik", formatNumber(metrics.precision_macro)),
            ];
        }
        $("#metricGrid").innerHTML = cards.join("");

        const chips = [
            ["en iyi tur", run.best_iteration],
            ["ağaç", run.trees],
            ["eğitim", formatNumber(run.train_seconds, 1) + " sn"],
            ["eğitim/doğr./test", run.n_train + " / " + run.n_val + " / " + run.n_test],
            ["özellik", run.n_features],
        ];
        if (run.optimized) {
            chips.push(["Optuna", (run.trials || []).length + " deneme"]);
        }
        $("#resultChips").innerHTML = chips.map(([label, value]) =>
            '<span class="chip">' + escapeHtml(label) + " <b>" + escapeHtml(value) + "</b></span>"
        ).join("");
        $("#resultBadge").textContent = task === "regression" ? "regresyon · test" : "sınıflandırma · test";

        renderImportance(run.feature_importance || []);
        state.history = run.history || [];
        drawHistory(state.history);
    }

    function renderImportance(rows) {
        const container = $("#importanceList");
        if (!rows.length) {
            container.innerHTML = '<p class="hint">Özellik önemi hesaplanamadı.</p>';
            return;
        }
        const max = Math.max.apply(null, rows.map((row) => Number(row.gain) || 0)) || 1;
        container.innerHTML = rows.slice(0, 14).map((row) => {
            const width = Math.max(2, (Number(row.gain) || 0) / max * 100);
            return '<div class="bar-row"><span class="name" title="' + escapeHtml(row.feature) + '">' +
                escapeHtml(row.feature) + '</span><span class="bar-track"><span class="bar-fill" style="width:' +
                width.toFixed(1) + '%"></span></span><span class="val">' + formatNumber(row.gain, 3) + "</span></div>";
        }).join("");
    }

    function drawHistory(history) {
        const canvas = $("#historyCanvas");
        if (!canvas) {
            return;
        }
        const context = canvas.getContext("2d");
        const ratio = window.devicePixelRatio || 1;
        const width = canvas.clientWidth || 600;
        const height = canvas.clientHeight || 220;
        canvas.width = Math.floor(width * ratio);
        canvas.height = Math.floor(height * ratio);
        context.setTransform(ratio, 0, 0, ratio, 0, 0);
        context.clearRect(0, 0, width, height);

        const points = (history || []).filter((point) => point.val !== null && point.val !== undefined);
        if (!points.length) {
            context.fillStyle = "#8b958f";
            context.font = "12px sans-serif";
            context.fillText("Eğri verisi yok", 16, 28);
            return;
        }
        const padding = { left: 46, right: 12, top: 14, bottom: 24 };
        const plotWidth = width - padding.left - padding.right;
        const plotHeight = height - padding.top - padding.bottom;
        let min = Infinity;
        let max = -Infinity;
        points.forEach((point) => {
            [point.train, point.val].forEach((value) => {
                if (value !== null && value !== undefined && Number.isFinite(Number(value))) {
                    min = Math.min(min, Number(value));
                    max = Math.max(max, Number(value));
                }
            });
        });
        if (!Number.isFinite(min) || !Number.isFinite(max)) {
            return;
        }
        if (max - min < 1e-9) {
            max = min + 1;
        }
        const x = (index) => padding.left + (points.length === 1 ? plotWidth / 2 : index / (points.length - 1) * plotWidth);
        const y = (value) => padding.top + (1 - (Number(value) - min) / (max - min)) * plotHeight;

        context.strokeStyle = "#e4e8e1";
        context.lineWidth = 1;
        context.font = "10px ui-monospace, monospace";
        context.fillStyle = "#8b958f";
        for (let step = 0; step <= 4; step += 1) {
            const value = min + (max - min) * step / 4;
            const py = y(value);
            context.beginPath();
            context.moveTo(padding.left, py);
            context.lineTo(width - padding.right, py);
            context.stroke();
            context.fillText(value.toFixed(3), 6, py + 3);
        }

        const drawLine = (key, color) => {
            context.beginPath();
            context.lineWidth = 2;
            context.strokeStyle = color;
            let started = false;
            points.forEach((point, index) => {
                const value = point[key];
                if (value === null || value === undefined || !Number.isFinite(Number(value))) {
                    return;
                }
                if (!started) {
                    context.moveTo(x(index), y(value));
                    started = true;
                } else {
                    context.lineTo(x(index), y(value));
                }
            });
            context.stroke();
        };
        drawLine("train", "#9aa39d");
        drawLine("val", "#0f766e");

        context.fillStyle = "#8b958f";
        context.fillText("tur " + points[0].iteration, padding.left, height - 6);
        const last = "tur " + points[points.length - 1].iteration;
        context.fillText(last, width - padding.right - context.measureText(last).width, height - 6);
    }

    async function refreshRuns() {
        try {
            const runs = await call("list_experiments", { limit: 200 });
            state.runs = runs || [];
            renderRuns();
            refreshPredictModels();
        } catch (error) {
            console.error(error);
        }
    }

    function runMetricText(run) {
        const metrics = run.metrics || {};
        if (run.task === "regression") {
            return "RMSE " + formatNumber(metrics.rmse, 3);
        }
        return "doğruluk " + formatPercent(metrics.accuracy);
    }

    function renderRuns() {
        const container = $("#runsList");
        if (!state.runs.length) {
            container.innerHTML = '<div class="empty card"><p>Henüz deney yok. İlk modelinizi eğitin.</p>' +
                '<button class="btn ghost" data-goto="train">Eğitime git</button></div>';
            $$("[data-goto]", container).forEach((button) => {
                button.addEventListener("click", () => showTab(button.dataset.goto));
            });
            $("#runDetail").classList.add("hidden");
            return;
        }
        container.innerHTML = state.runs.map((run) => {
            const optimized = run.optimized ? '<span class="badge warn">Optuna</span>' : "";
            return '<div class="run-card" data-id="' + escapeHtml(run.id) + '">' +
                '<div class="run-main"><div class="run-title"><strong>' + escapeHtml(run.name || "Deney") +
                "</strong><span class=\"badge\">" + escapeHtml(run.task === "regression" ? "regresyon" : "sınıflandırma") +
                "</span>" + optimized + '</div><div class="run-meta">' + escapeHtml(formatDate(run.created_at)) +
                " · " + escapeHtml(runMetricText(run)) + " · " + escapeHtml(run.n_features) + " özellik</div></div>" +
                '<div class="run-actions">' +
                '<button class="btn ghost small" data-act="detail">Detay</button>' +
                '<button class="btn ghost small" data-act="predict">Tahmin</button>' +
                '<button class="btn ghost small" data-act="export">Dışa aktar</button>' +
                '<button class="btn danger small" data-act="delete">Sil</button>' +
                "</div></div>";
        }).join("");
    }

    function findRun(id) {
        return state.runs.find((run) => run.id === id);
    }

    async function handleRunAction(event) {
        const button = event.target.closest("button[data-act]");
        if (!button) {
            return;
        }
        const card = button.closest(".run-card");
        const run = card ? findRun(card.dataset.id) : null;
        if (!run) {
            return;
        }
        const action = button.dataset.act;
        if (action === "detail") {
            showRunDetail(run);
        } else if (action === "predict") {
            state.predictRun = run;
            showTab("predict");
            $("#predictModelSelect").value = run.id;
            renderPredictForm(run);
        } else if (action === "export") {
            await exportRun(run);
        } else if (action === "delete") {
            if (!window.confirm("Bu deney ve model dosyası silinsin mi?")) {
                return;
            }
            try {
                await call("delete_experiment", { id: run.id });
                toast("Deney silindi");
                await refreshRuns();
            } catch (error) {
                toast(error.message, true);
            }
        }
    }

    async function exportRun(run) {
        if (!run.model_path) {
            toast("Model dosyası bulunamadı", true);
            return;
        }
        const name = (run.name || "model").replace(/[^\w.-]+/g, "_") + ".xgblab";
        const result = await saveFile(run.model_path, name);
        toast(result.ok ? "Model kaydedildi" : (result.message || "Kaydetme iptal edildi"), !result.ok);
    }

    function showRunDetail(run) {
        $("#runDetail").classList.remove("hidden");
        $("#runDetailTitle").textContent = run.name || "Deney";
        const metrics = run.metrics || {};
        const kv = [
            ["Kimlik", run.id],
            ["Görev", run.task],
            ["Hedef", run.target],
            ["Tarih", formatDate(run.created_at)],
            ["Satır", run.n_train + " eğitim / " + run.n_val + " doğrulama / " + run.n_test + " test"],
            ["Özellik", run.n_features],
            ["En iyi tur", run.best_iteration],
            ["Ağaç", run.trees || "—"],
            ["Süre", formatNumber(run.train_seconds, 1) + " sn"],
            ["Optuna", run.optimized ? "evet" : "hayır"],
            ["Model", run.model_path],
        ];
        const kvHtml = kv.map(([key, value]) =>
            "<dt>" + escapeHtml(key) + "</dt><dd>" + escapeHtml(value) + "</dd>"
        ).join("");

        let metricHtml = "";
        if (run.task === "regression") {
            metricHtml = [
                metricCard("RMSE", formatNumber(metrics.rmse)),
                metricCard("MAE", formatNumber(metrics.mae)),
                metricCard("R²", formatNumber(metrics.r2)),
                metricCard("MAPE", metrics.mape == null ? "—" : formatNumber(metrics.mape, 1) + "%"),
            ].join("");
        } else {
            metricHtml = [
                metricCard("Doğruluk", formatPercent(metrics.accuracy)),
                metricCard("F1 (makro)", formatNumber(metrics.f1_macro)),
                metricCard("AUC", metrics.auc == null ? "—" : formatNumber(metrics.auc)),
                metricCard("Kesinlik", formatNumber(metrics.precision_macro)),
            ].join("");
        }

        let confusion = "";
        if (run.task === "classification" && metrics.confusion_matrix) {
            const labels = metrics.labels || [];
            confusion = '<div class="table-wrap"><table class="preview"><thead><tr><th>gerçek \\ tahmin</th>' +
                labels.map((label) => "<th>" + escapeHtml(label) + "</th>").join("") + "</tr></thead><tbody>" +
                metrics.confusion_matrix.map((row, index) =>
                    "<tr><th>" + escapeHtml(labels[index] || index) + "</th>" +
                    row.map((value) => '<td class="num">' + escapeHtml(value) + "</td>").join("") + "</tr>"
                ).join("") + "</tbody></table></div>";
        }

        const importance = (run.feature_importance || []).length
            ? renderImportanceHtml(run.feature_importance)
            : '<p class="hint">Özellik önemi kaydedilmemiş.</p>';

        $("#runDetailBody").innerHTML =
            '<div class="kv">' + kvHtml + "</div>" +
            '<div class="metric-grid" style="margin-top:14px">' + metricHtml + "</div>" +
            confusion +
            '<div class="card-head" style="margin-top:16px"><h2>Özellik önemi</h2></div>' + importance +
            '<div class="card-head" style="margin-top:16px"><h2>Parametreler</h2></div>' +
            '<div class="table-wrap"><pre style="margin:0;padding:12px;font-family:var(--mono);font-size:11.5px;white-space:pre-wrap">' +
            escapeHtml(JSON.stringify(run.params || {}, null, 2)) + "</pre></div>" +
            (run.notes ? '<p class="hint" style="margin-top:12px">Not: ' + escapeHtml(run.notes) + "</p>" : "");
    }

    function renderImportanceHtml(rows) {
        const max = Math.max.apply(null, rows.map((row) => Number(row.gain) || 0)) || 1;
        return '<div class="bars">' + rows.slice(0, 14).map((row) => {
            const width = Math.max(2, (Number(row.gain) || 0) / max * 100);
            return '<div class="bar-row"><span class="name">' + escapeHtml(row.feature) +
                '</span><span class="bar-track"><span class="bar-fill" style="width:' + width.toFixed(1) +
                '%"></span></span><span class="val">' + formatNumber(row.gain, 3) + "</span></div>";
        }).join("") + "</div>";
    }

    function refreshPredictModels() {
        const select = $("#predictModelSelect");
        if (!select) {
            return;
        }
        if (!state.runs.length) {
            select.innerHTML = '<option value="">Model yok</option>';
            $("#predictEmpty").classList.remove("hidden");
            $("#predictBody").classList.add("hidden");
            return;
        }
        const current = select.value || (state.predictRun && state.predictRun.id) || "";
        select.innerHTML = state.runs.map((run) =>
            '<option value="' + escapeHtml(run.id) + '">' + escapeHtml(run.name || run.id) + " · " +
            escapeHtml(run.task === "regression" ? "regresyon" : "sınıflandırma") + "</option>"
        ).join("");
        if (current && state.runs.some((run) => run.id === current)) {
            select.value = current;
        }
        $("#predictEmpty").classList.add("hidden");
        $("#predictBody").classList.remove("hidden");
        const run = findRun(select.value);
        if (run) {
            renderPredictForm(run);
        }
    }

    function renderPredictForm(run) {
        state.predictRun = run;
        $("#predictTaskBadge").textContent = run.task === "regression"
            ? "regresyon"
            : "sınıflandırma · " + ((run.classes || []).length) + " sınıf";
        const schema = run.input_schema || [];
        if (!schema.length) {
            $("#predictForm").innerHTML = '<p class="hint">Bu modelde girdi şeması kaydedilmemiş.</p>';
            return;
        }
        $("#predictForm").innerHTML = schema.map((spec) => {
            const name = escapeHtml(spec.name);
            if (spec.type === "numeric") {
                return '<label class="field"><span>' + name + '</span><input type="number" step="any" data-name="' +
                    name + '" placeholder="0"></label>';
            }
            const options = (spec.categories || []).map((category) =>
                '<option value="' + escapeHtml(category) + '">' + escapeHtml(category) + "</option>"
            ).join("");
            return '<label class="field"><span>' + name + '</span><select data-name="' + name + '">' +
                '<option value="">(boş / eksik)</option>' + options +
                '<option value="__diger__">Diğer (listede yok)</option></select></label>';
        }).join("");
        $("#predictResult").classList.add("hidden");
    }

    async function doPredict() {
        if (!state.predictRun) {
            return;
        }
        const values = {};
        $$("#predictForm [data-name]").forEach((input) => {
            values[input.dataset.name] = input.value;
        });
        $("#predictBtn").disabled = true;
        try {
            const result = await call("predict", { id: state.predictRun.id, values: values });
            $("#predictResult").classList.remove("hidden");
            if (state.predictRun.task === "regression") {
                $("#predictionValue").textContent = formatNumber(result.prediction, 4);
                $("#predictionHint").textContent = "Regresyon tahmini";
            } else {
                $("#predictionValue").textContent = result.prediction;
                $("#predictionHint").textContent = result.probability == null
                    ? "Sınıf tahmini"
                    : "Tahmin olasılığı: " + formatPercent(result.probability);
            }
        } catch (error) {
            toast(error.message, true);
        } finally {
            $("#predictBtn").disabled = false;
        }
    }

    async function runSelfTest() {
        const button = $("#selfTestBtn");
        button.disabled = true;
        button.textContent = "Test ediliyor…";
        try {
            const result = await call("self_test", {});
            const checks = result.checks || [];
            $("#selfTestResult").innerHTML = checks.map((check) =>
                '<div class="check ' + (check.ok ? "ok" : "bad") + '"><span class="mark">' +
                (check.ok ? "✓" : "✕") + "</span><div><strong>" + escapeHtml(check.name) +
                "</strong><small>" + escapeHtml(check.detail) + "</small></div></div>"
            ).join("");
            $("#systemBadge").textContent = result.ok ? "sağlıklı" : "sorun var";
            $("#systemBadge").className = "badge " + (result.ok ? "ok" : "bad");
            toast(result.ok ? "Tüm testler geçti" : "Bazı testler başarısız", !result.ok);
        } catch (error) {
            toast(error.message, true);
        } finally {
            button.disabled = false;
            button.textContent = "Kendi kendini test et";
        }
    }

    function renderSystem(info) {
        const kv = [
            ["Uygulama", (info.app || "XGBoost Lab Pro") + " " + (info.version || "")],
            ["Python", info.python || "—"],
            ["NumPy", info.numpy || "—"],
            ["XGBoost", info.xgboost || (info.load_error ? "yüklenemedi" : "—")],
            ["Deney sayısı", info.experiments],
            ["Model klasörü", info.models_dir || "—"],
        ];
        $("#systemInfo").innerHTML = kv.map(([key, value]) =>
            "<dt>" + escapeHtml(key) + "</dt><dd>" + escapeHtml(value) + "</dd>"
        ).join("");
        const storage = [
            ["Uygulama deposu", info.files_dir || "—"],
            ["Model deposu", info.models_dir || "—"],
            ["Veritabanı", info.files_dir ? info.files_dir + "/xgboost_lab.db" : "—"],
        ];
        $("#storageInfo").innerHTML = storage.map(([key, value]) =>
            "<dt>" + escapeHtml(key) + "</dt><dd>" + escapeHtml(value) + "</dd>"
        ).join("");
        if (info.load_error) {
            $("#systemBadge").textContent = "XGBoost yüklenemedi";
            $("#systemBadge").className = "badge bad";
            setStatus("XGBoost yok", "err");
        } else {
            $("#systemBadge").textContent = "hazır";
            $("#systemBadge").className = "badge ok";
            setStatus("XGBoost " + (info.xgboost || ""), "ok");
        }
    }

    function bindActions() {
        $("#pickCsv").addEventListener("click", async () => {
            const picked = await pickFile("csv");
            if (picked) {
                await loadCsv(picked);
            }
        });
        $("#importModel").addEventListener("click", async () => {
            const picked = await pickFile("model");
            if (!picked) {
                return;
            }
            try {
                await call("import_model", { path: picked.path, name: picked.name });
                toast("Model içe aktarıldı");
                await refreshRuns();
                showTab("runs");
            } catch (error) {
                toast(error.message, true);
            }
        });
        $("#targetSelect").addEventListener("change", () => {
            $("#taskSelect").dataset.touched = "";
            syncTaskFromTarget();
        });
        $("#taskSelect").addEventListener("change", () => {
            $("#taskSelect").dataset.touched = "1";
        });
        $("#goTrain").addEventListener("click", () => showTab("train"));
        $("#trainBtn").addEventListener("click", trainModel);
        $("#optimize").addEventListener("change", () => {
            $("#optunaFields").classList.toggle("hidden", !$("#optimize").checked);
        });
        $("#refreshRuns").addEventListener("click", refreshRuns);
        $("#runsList").addEventListener("click", handleRunAction);
        $("#closeRunDetail").addEventListener("click", () => $("#runDetail").classList.add("hidden"));
        $("#predictModelSelect").addEventListener("change", () => {
            const run = findRun($("#predictModelSelect").value);
            if (run) {
                renderPredictForm(run);
            }
        });
        $("#predictBtn").addEventListener("click", doPredict);
        $("#selfTestBtn").addEventListener("click", runSelfTest);
        $("#openLicensesBtn").addEventListener("click", () => {
            window.location.href = "../licenses/index.html";
        });
        $("#resultExport").addEventListener("click", () => {
            if (state.currentRun) {
                exportRun(state.currentRun);
            }
        });
        $("#resultPredict").addEventListener("click", () => {
            if (state.currentRun) {
                state.predictRun = state.currentRun;
                $("#predictModelSelect").value = state.currentRun.id;
                renderPredictForm(state.currentRun);
            }
        });
        window.addEventListener("resize", () => {
            if (state.history.length) {
                drawHistory(state.history);
            }
        });
    }

    async function init() {
        bindTabs();
        bindActions();
        try {
            const info = await call("app_info", {});
            state.appInfo = info;
            renderSystem(info);
            if (!info.load_error) {
                setStatus("XGBoost " + (info.xgboost || ""), "ok");
            }
        } catch (error) {
            console.error(error);
            setStatus("motor hatası", "err");
            toast(error.message, true);
        }
        await refreshRuns();
    }

    document.addEventListener("DOMContentLoaded", init);
})();
