/* Viabilidad — interactividad con tabla dinámica de flujos */
(function () {
  var $ = function (id) { return document.getElementById(id); };

  window.app = window.app || {};

  // Base de la API: /tools en la ruta LTI, /demo en la ruta de pruebas.
  var IN_LTI = window.location.pathname.indexOf("/tools") === 0;
  var API_BASE = IN_LTI ? "/tools" : "/demo";
  function apiUrl(path) {
    if (!IN_LTI) return API_BASE + path;
    return API_BASE + path + (path.indexOf("?") >= 0 ? "&" : "?") + "session=" + encodeURIComponent(window.sessionToken || "");
  }

  var fmt = function (v, dec) {
    if (v == null) return "—";
    return v.toLocaleString("es-ES", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  };

  // Inicializar tabla con 3 años de ejemplo (el año 0 es la inversión inicial)
  window.app.initFlujos = function () {
    var body = $("flujos-body");
    if (!body) return;
    body.innerHTML = "";
    app.addFilaFlujo(1, 12000);
    app.addFilaFlujo(2, 12000);
    app.addFilaFlujo(3, 12000);
  };

  window.app.addFlujo = function () {
    var body = $("flujos-body");
    var periodo = body.rows.length + 1;
    app.addFilaFlujo(periodo, "");
  };

  window.app.addFilaFlujo = function (periodo, valor) {
    var body = $("flujos-body");
    var tr = document.createElement("tr");

    var tdPeriodo = document.createElement("td");
    tdPeriodo.style.cssText = "padding:6px 8px;border-bottom:1px solid #e5e7eb;font-family:monospace;font-size:12px;";
    tdPeriodo.textContent = String(periodo);

    var tdInput = document.createElement("td");
    tdInput.style.cssText = "padding:6px 8px;border-bottom:1px solid #e5e7eb;";
    var input = document.createElement("input");
    input.type = "number";
    input.step = "0.01";
    input.value = valor;
    input.style.cssText = "width:100%;padding:4px 6px;font-size:12px;border:1px solid #d1d5db;border-radius:6px;";
    tdInput.appendChild(input);

    var tdAccion = document.createElement("td");
    tdAccion.style.cssText = "padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:center;";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "×";
    btn.title = "Quitar este periodo";
    btn.style.cssText = "background:#fee2e2;color:#991b1b;border:none;border-radius:6px;padding:2px 9px;font-size:14px;cursor:pointer;";
    btn.onclick = function () { app.removeFlujo(btn); };
    tdAccion.appendChild(btn);

    tr.appendChild(tdPeriodo);
    tr.appendChild(tdInput);
    tr.appendChild(tdAccion);
    body.appendChild(tr);
    app.renumerarPeriodos();
  };

  window.app.renumerarPeriodos = function () {
    var body = $("flujos-body");
    Array.prototype.forEach.call(body.rows, function (tr, i) {
      tr.cells[0].textContent = String(i + 1);
    });
  };

  window.app.removeFlujo = function (btn) {
    var tr = btn.closest("tr");
    if (tr) tr.remove();
    app.renumerarPeriodos();
  };

  window.app.calcViabilidad = function () {
    var msg = $("msgViab");
    var kpis = $("kpisViab");
    var tabla = $("tablaViab");

    msg.textContent = "Calculando…";
    kpis.innerHTML = "";
    tabla.innerHTML = "";

    var inversion = parseFloat($("inv-inicial").value) || 0;
    var tasa = parseFloat($("tasa").value) || 0;

    // Leer flujos de la tabla dinámica
    var flujos = [];
    var body = $("flujos-body");
    Array.prototype.forEach.call(body.rows, function (tr) {
      var input = tr.querySelector("input");
      var v = input ? parseFloat(input.value) : 0;
      flujos.push(isNaN(v) ? 0 : v);
    });

    if (flujos.length === 0) {
      msg.textContent = "Añade al menos un periodo de flujo de caja.";
      return;
    }

    fetch(apiUrl("/viabilidad/calcular"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        inversion_inicial: inversion,
        tasa_descuento: tasa,
        flujos: flujos,
      }),
    })
      .then(function (res) {
        if (!res.ok) {
          return res.text().then(function (txt) { throw new Error("HTTP " + res.status + (txt ? ": " + txt : "")); });
        }
        return res.json();
      })
      .then(function (r) {
        msg.textContent = "";

        kpis.innerHTML = "" +
          '<div class="kpi"><div class="v" style="color:#166534;">' + fmt(r.van, 2) + ' €</div><div class="l">VAN</div></div>' +
          '<div class="kpi"><div class="v" style="color:#166534;">' + fmt(r.tir, 1) + ' %</div><div class="l">TIR</div></div>' +
          '<div class="kpi"><div class="v" style="color:#166534;">' + fmt(r.payback, 2) + ' años</div><div class="l">Payback</div></div>' +
          '<div class="kpi"><div class="v" style="color:#6b7280;">' + fmt(r.inversion_inicial, 2) + ' €</div><div class="l">Inversión inicial</div></div>';

        var html = '<table style="width:100%;border-collapse:collapse;font-size:12px;">' +
          '<thead><tr>' +
          '<th style="text-align:left;padding:6px;border-bottom:2px solid #1f6f53;">PERIODO</th>' +
          '<th style="text-align:right;padding:6px;border-bottom:2px solid #1f6f53;">FLUJO</th>' +
          '<th style="text-align:right;padding:6px;border-bottom:2px solid #1f6f53;">FACTOR DESC.</th>' +
          '<th style="text-align:right;padding:6px;border-bottom:2px solid #1f6f53;">FLUJO DESC.</th>' +
          '<th style="text-align:right;padding:6px;border-bottom:2px solid #1f6f53;">ACUMULADO</th>' +
          '</tr></thead><tbody>';
        r.tabla.forEach(function (f) {
          html += '<tr>' +
            '<td style="padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + f.periodo + '</td>' +
            '<td style="text-align:right;padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + fmt(f.flujo, 2) + '</td>' +
            '<td style="text-align:right;padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + fmt(f.factor_descuento, 6) + '</td>' +
            '<td style="text-align:right;padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + fmt(f.flujo_descontado, 2) + '</td>' +
            '<td style="text-align:right;padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + fmt(f.acumulado, 2) + '</td>' +
            '</tr>';
        });
        html += '</tbody></table>';
        tabla.innerHTML = '<div style="max-height:300px;overflow-y:auto;border:1px solid #e5e7eb;border-radius:6px;">' + html + '</div>';
      })
      .catch(function (e) {
        msg.textContent = "Error: " + e.message;
      });
  };

  window.app.limpiar = function () {
    $("inv-inicial").value = "50000";
    $("tasa").value = "5";
    $("msgViab").textContent = "";
    $("kpisViab").innerHTML = "";
    $("tablaViab").innerHTML = "";
    app.initFlujos();
  };

  // Auto-inicializar al cargar
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { app.initFlujos(); });
  } else {
    app.initFlujos();
  }
})();
