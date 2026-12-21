/* Diseño de Producto — interactividad (PDS, AMFE, Ishikawa, QFD) */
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

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // ---------- Pestañas ----------
  window.app.sub = function (s) {
    ["sub-pds", "sub-amfe", "sub-ishikawa", "sub-qfd"].forEach(function (id) {
      document.getElementById(id).classList.add("hidden");
    });
    ["tab-pds", "tab-amfe", "tab-ishikawa", "tab-qfd"].forEach(function (id) {
      document.getElementById(id).classList.remove("active");
    });
    document.getElementById("sub-" + s).classList.remove("hidden");
    document.getElementById("tab-" + s).classList.add("active");
  };

  // ---------- PDS ----------
  // (calcDiseno maneja PDS más abajo)

  // ---------- AMFE ----------
  window.app.addFilaAMFE = function () {
    var tbody = $("filas-amfe");
    var tr = document.createElement("tr");
    tr.innerHTML =
      '<td><input class="diseno-input" placeholder="Componente"></td>' +
      '<td><input class="diseno-input" placeholder="Modo de fallo"></td>' +
      '<td><input class="diseno-input" type="number" value="5"></td>' +
      '<td><input class="diseno-input" type="number" value="3"></td>' +
      '<td><input class="diseno-input" type="number" value="4"></td>';
    tbody.appendChild(tr);
  };

  // ==================================================================
  // QFD — Casa de la Calidad
  // Estructura fiel al original: 3 recuadros de gestión de CÓMOs,
  // matriz editable QUÉ × CÓMO y resultados por columna técnica.
  // ==================================================================
  window.app.qfdComos = ["Requisito 1", "Requisito 2"];
  window.app.qfdFilas = [
    { que: "Fácil de limpiar", importancia: 5, valores: [9, 0] },
    { que: "Ligero", importancia: 8, valores: [0, 9] }
  ];

  window.app.qfdAviso = function (mensaje, tipo) {
    var el = $("qfd-aviso");
    if (!el) return;
    var color = tipo === "error" ? "var(--bad)" : (tipo === "ok" ? "var(--ok)" : "var(--warn)");
    el.innerHTML = mensaje ? '<span style="color:' + color + ';font-weight:600">' + mensaje + "</span>" : "";
  };

  // Lee las filas actuales de la tabla (el DOM es la fuente de verdad).
  window.app.qfdLeerFilas = function () {
    var filas = [];
    $("qfd-matriz-body").querySelectorAll("tr").forEach(function (tr) {
      var que = tr.querySelector(".qfd-que").value;
      var imp = parseFloat(tr.querySelector(".qfd-imp").value) || 0;
      var valores = [];
      tr.querySelectorAll(".qfd-rel").forEach(function (input) {
        valores.push(parseFloat(input.value) || 0);
      });
      filas.push({ que: que, importancia: imp, valores: valores });
    });
    return filas;
  };

  // Pinta cabecera y cuerpo de la matriz a partir de qfdComos + filas.
  window.app.qfdRenderMatriz = function (filas) {
    if (filas) window.app.qfdFilas = filas;
    var comos = window.app.qfdComos;

    // Cabecera
    var head = $("qfd-matriz-head");
    var h = "<tr><th>Necesidades (QUÉ)</th><th>Importancia</th>";
    comos.forEach(function (como) {
      h += "<th>CÓMO: " + esc(como) + "</th>";
    });
    h += "<th></th></tr>";
    head.innerHTML = h;

    // Cuerpo
    var body = $("qfd-matriz-body");
    var html = "";
    window.app.qfdFilas.forEach(function (fila, i) {
      html += '<tr data-i="' + i + '">';
      html += '<td><input class="qfd-celda qfd-que" value="' + esc(fila.que) + '" placeholder="Necesidad del cliente"></td>';
      html += '<td><input class="qfd-celda qfd-celda-num qfd-imp" type="number" min="0" max="1000" step="any" value="' + esc(fila.importancia) + '"></td>';
      comos.forEach(function (_, j) {
        var v = fila.valores && fila.valores[j] != null ? fila.valores[j] : 0;
        html += '<td><input class="qfd-celda qfd-celda-rel qfd-rel" type="number" min="0" max="9" step="1" value="' + esc(v) + '"></td>';
      });
      html += '<td><button type="button" class="qfd-fila-borrar" title="Eliminar fila" onclick="app.qfdEliminarFila(' + i + ')">✕</button></td>';
      html += "</tr>";
    });
    body.innerHTML = html;

    // Selectores de renombrar / eliminar
    ["qfd-renombrar-sel", "qfd-eliminar-sel"].forEach(function (id) {
      var sel = $(id);
      if (!sel) return;
      var previo = sel.value;
      var opciones = "";
      comos.forEach(function (como, i) {
        opciones += '<option value="' + i + '">CÓMO: ' + esc(como) + "</option>";
      });
      sel.innerHTML = opciones;
      if (previo && comos[parseInt(previo, 10)]) sel.value = previo;
    });
  };

  window.app.qfdAnadirFila = function () {
    var filas = app.qfdLeerFilas();
    filas.push({
      que: "",
      importancia: 1,
      valores: window.app.qfdComos.map(function () { return 0; })
    });
    app.qfdRenderMatriz(filas);
    app.qfdAviso("");
  };

  window.app.qfdEliminarFila = function (i) {
    var filas = app.qfdLeerFilas();
    if (i < 0 || i >= filas.length) return;
    filas.splice(i, 1);
    app.qfdRenderMatriz(filas);
    app.qfdAviso("");
  };

  window.app.qfdAnadirComo = function () {
    var input = $("qfd-nuevo-como");
    var nombre = (input.value || "").trim();
    if (!nombre) {
      app.qfdAviso("Escribe el nombre de la característica.", "error");
      return;
    }
    if (window.app.qfdComos.some(function (c) { return c.toLowerCase() === nombre.toLowerCase(); })) {
      app.qfdAviso("Esa característica ya existe.", "error");
      return;
    }
    var filas = app.qfdLeerFilas();
    window.app.qfdComos.push(nombre);
    filas.forEach(function (f) { f.valores.push(0); });
    app.qfdRenderMatriz(filas);
    input.value = "";
    app.qfdAviso("Columna CÓMO añadida: " + esc(nombre), "ok");
  };

  window.app.qfdRenombrarComo = function () {
    var sel = $("qfd-renombrar-sel");
    var input = $("qfd-renombrar-nombre");
    var idx = parseInt(sel.value, 10);
    var nombre = (input.value || "").trim();
    if (isNaN(idx) || !window.app.qfdComos[idx]) {
      app.qfdAviso("Selecciona una columna CÓMO.", "error");
      return;
    }
    if (!nombre) {
      app.qfdAviso("Escribe el nuevo nombre.", "error");
      return;
    }
    var filas = app.qfdLeerFilas();
    window.app.qfdComos[idx] = nombre;
    app.qfdRenderMatriz(filas);
    input.value = "";
    app.qfdAviso("Columna renombrada a: " + esc(nombre), "ok");
  };

  window.app.qfdEliminarComo = function () {
    if (window.app.qfdComos.length <= 1) {
      app.qfdAviso("⚠️ Debe quedar al menos una columna CÓMO en la matriz.", "error");
      return;
    }
    var sel = $("qfd-eliminar-sel");
    var idx = parseInt(sel.value, 10);
    if (isNaN(idx) || !window.app.qfdComos[idx]) {
      app.qfdAviso("Selecciona una columna CÓMO.", "error");
      return;
    }
    var filas = app.qfdLeerFilas();
    var eliminada = window.app.qfdComos[idx];
    window.app.qfdComos.splice(idx, 1);
    filas.forEach(function (f) { f.valores.splice(idx, 1); });
    app.qfdRenderMatriz(filas);
    app.qfdAviso("Columna eliminada: " + esc(eliminada), "ok");
  };

  window.app.qfdCalcular = function () {
    var target = $("res-qfd");
    var filas = app.qfdLeerFilas();

    if (filas.length === 0) {
      target.innerHTML = '<div style="color:var(--warn);">Añade al menos una fila QUÉ.</div>';
      return;
    }
    if (window.app.qfdComos.length === 0) {
      target.innerHTML = '<div style="color:var(--warn);">Añade al menos una columna CÓMO.</div>';
      return;
    }

    var requisitos = filas.map(function (f, i) {
      return { id: i + 1, nombre: f.que, importancia: f.importancia };
    });
    var tecnicas = window.app.qfdComos.map(function (c, j) {
      return { id: j + 1, nombre: c };
    });
    var matriz = filas.map(function (f) { return f.valores; });

    target.innerHTML = '<div style="color:var(--muted);">Calculando…</div>';

    fetch(apiUrl("/diseno/calcular"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sub: "qfd",
        requisitos: requisitos,
        tecnicas: tecnicas,
        matriz: matriz
      })
    })
      .then(function (res) { return res.json(); })
      .then(function (r) {
        var html = "";

        (r.alertas || []).forEach(function (a) {
          html += '<div style="background:#fffbeb;border:1px solid #fcd34d;border-radius:8px;padding:8px 10px;margin-bottom:8px;color:#92400e;font-size:12.5px;">' + esc(a) + "</div>";
        });
        if (!r.alertas || r.alertas.length === 0) {
          html += '<div style="background:#f0fdf4;border:1px solid #86efac;border-radius:8px;padding:8px 10px;margin-bottom:8px;color:#166534;font-size:12.5px;">✅ Multiplicaciones verificadas con éxito. Escala 9-3-1-0 respetada.</div>';
        }

        html += '<div style="font-weight:700;margin:10px 0 6px;">Ranking Técnico (Priorización de características para el diseño):</div>';
        html += '<table class="diseno-table"><thead><tr>' +
          '<th>Característica técnica (CÓMO)</th>' +
          '<th style="text-align:center">Puntuación Absoluta</th>' +
          '<th style="text-align:center">% Importancia Relativa</th>' +
          "</tr></thead><tbody>";
        (r.filas || []).forEach(function (f, i) {
          var medalla = i === 0 ? " 🥇" : (i === 1 ? " 🥈" : (i === 2 ? " 🥉" : ""));
          html += '<tr>' +
            "<td><strong>" + esc(f.tecnica) + "</strong>" + medalla + "</td>" +
            '<td style="text-align:center">' + esc(f.puntuacion_absoluta) + "</td>" +
            '<td style="text-align:center">' + esc(f.porcentaje) + "</td>" +
            "</tr>";
        });
        html += '<tr><td style="text-align:right"><strong>TOTAL</strong></td>' +
          '<td style="text-align:center"><strong>' + esc(r.total) + "</strong></td>" +
          '<td style="text-align:center"><strong>' + (r.total > 0 ? "100.0 %" : "0.0 %") + "</strong></td></tr>";
        html += "</tbody></table>";

        target.innerHTML = html;
      })
      .catch(function (e) {
        target.innerHTML = '<div style="color:var(--bad);">Error: ' + esc(e.message) + "</div>";
      });
  };

  // ---------- Cálculo (PDS, AMFE, Ishikawa) ----------
  window.app.calcDiseno = function (sub) {
    var target = sub === "pds" ? $("res-pds") :
                 sub === "amfe" ? $("res-amfe") : $("res-ishikawa");

    if (sub === "pds") {
      var texto = $("pds-texto").value;
      if (!texto.trim()) { target.innerHTML = '<div style="color:var(--bad);">Escribe algo primero.</div>'; return; }

      fetch(apiUrl("/diseno/calcular"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sub: "pds", texto: texto }),
      })
        .then(function (res) { return res.json(); })
        .then(function (r) {
          var html = '<div style="margin-bottom:10px;"><strong>Requisitos detectados (' + r.total + '):</strong></div><table class="diseno-table">' +
            '<thead><tr>' +
            '<th style="text-align:left;">ID</th>' +
            '<th style="text-align:left;">Tipo</th>' +
            '<th style="text-align:left;">Descripción</th>' +
            '</tr></thead><tbody>';
          (r.requisitos || []).forEach(function (req) {
            html += '<tr>' +
              '<td>' + esc(req.id) + '</td>' +
              '<td>' + esc(req.tipo) + '</td>' +
              '<td>' + esc(req.descripcion) + '</td>' +
              '</tr>';
          });
          html += '</tbody></table>';
          target.innerHTML = html;
        })
        .catch(function (e) { target.innerHTML = '<div style="color:var(--bad);">Error: ' + esc(e.message) + '</div>'; });
    } else if (sub === "amfe") {
      var filas = [];
      $("filas-amfe").querySelectorAll("tr").forEach(function (tr) {
        var inputs = tr.querySelectorAll("input");
        if (inputs.length === 5) {
          filas.push({
            componente: inputs[0].value,
            modo_fallo: inputs[1].value,
            severidad: parseFloat(inputs[2].value) || 0,
            ocurrencia: parseFloat(inputs[3].value) || 0,
            deteccion: parseFloat(inputs[4].value) || 0,
          });
        }
      });
      if (filas.length === 0) { target.innerHTML = '<div style="color:var(--bad);">Añade al menos una fila.</div>'; return; }

      fetch(apiUrl("/diseno/calcular"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sub: "amfe", filas: filas }),
      })
        .then(function (res) { return res.json(); })
        .then(function (r) {
          var html = '<table class="diseno-table">' +
            '<thead><tr>' +
            '<th>Componente</th><th>Modo fallo</th><th>S</th><th>O</th><th>D</th><th>NPR</th><th>Sugerencia</th>' +
            '</tr></thead><tbody>';
          (r.filas || []).forEach(function (f) {
            var esUrgente = f.sugerencia_sistema && f.sugerencia_sistema.includes("🔴");
            var esMedia = f.sugerencia_sistema && f.sugerencia_sistema.includes("🟠");
            var cls = esUrgente ? "diseno-npr-urgente" : (esMedia ? "diseno-npr-media" : "diseno-npr-bajo");
            html += '<tr>' +
              '<td>' + esc(f.componente) + '</td>' +
              '<td>' + esc(f.modo_fallo) + '</td>' +
              '<td style="text-align:center">' + esc(f.severidad) + '</td>' +
              '<td style="text-align:center">' + esc(f.ocurrencia) + '</td>' +
              '<td style="text-align:center">' + esc(f.deteccion) + '</td>' +
              '<td style="text-align:center" class="' + cls + '">' + esc(f.npr) + '</td>' +
              '<td>' + esc(f.sugerencia_sistema) + '</td>' +
              '</tr>';
          });
          html += '</tbody></table>';
          target.innerHTML = html;
        })
        .catch(function (e) { target.innerHTML = '<div style="color:var(--bad);">Error: ' + esc(e.message) + '</div>'; });
    } else if (sub === "ishikawa") {
      var categoria = $("ishikawa-categoria").value;
      var causa = $("ishikawa-causa").value;
      if (!causa.trim()) { target.innerHTML = '<div style="color:var(--bad);">Escribe la causa primero.</div>'; return; }

      fetch(apiUrl("/diseno/calcular"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sub: "ishikawa", problema: causa, categoria: categoria }),
      })
        .then(function (res) { return res.json(); })
        .then(function (r) {
          var html = '<div style="margin-bottom:10px;"><strong>Categoría:</strong> ' + esc(r.categoria || categoria) + '</div>' +
            '<div style="margin-bottom:10px;"><strong>Causa evaluada:</strong> ' + esc(r.causa || causa) + '</div>' +
            '<div style="margin-top:8px"><strong>Resultado:</strong> ' + esc(r.resultado || "Causa registrada correctamente.") + '</div>';
          target.innerHTML = html;
        })
        .catch(function (e) { target.innerHTML = '<div style="color:var(--bad);">Error: ' + esc(e.message) + '</div>'; });
    }
  };

  // Inicializar la matriz QFD al cargar
  function initQFD() {
    var body = $("qfd-matriz-body");
    if (body) app.qfdRenderMatriz(window.app.qfdFilas);
    // Permite abrir una pestaña concreta por URL: /demo/diseno?tab=qfd
    try {
      var tab = new URLSearchParams(window.location.search).get("tab");
      if (tab && ["pds", "amfe", "ishikawa", "qfd"].indexOf(tab) !== -1) app.sub(tab);
    } catch (e) { /* navegadores sin URLSearchParams */ }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initQFD);
  } else {
    initQFD();
  }
})();
