/* Planificador — interactividad completa: PERT/CPM, Zaderenko, EVM */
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

  // ---------- Helpers ----------
  // Aproximación de Abramowitz-Stegun para Φ(x)
  window.app._normalCDF = function (x) {
    var sign = x < 0 ? -1 : 1, ax = Math.abs(x);
    var t = 1 / (1 + 0.2316419 * ax);
    var d = 0.3989422804014327 * Math.exp(-ax * ax / 2);
    var p = d * t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return sign < 0 ? p : 1 - p;
  };

  function inp(type, value, placeholder, align) {
    var e = document.createElement("input");
    e.type = type;
    if (type === "number") e.step = "any";
    e.value = value == null ? "" : String(value);
    if (placeholder) e.placeholder = placeholder;
    e.style.cssText = "width:100%;padding:4px 6px;font-size:12px;border:1px solid #d1d5db;border-radius:6px;" + (align ? "text-align:" + align + ";" : "");
    return e;
  }
  function delBtn(fn) {
    var b = document.createElement("button");
    b.type = "button"; b.textContent = "×"; b.title = "Quitar fila";
    b.style.cssText = "background:#fee2e2;color:#991b1b;border:none;border-radius:6px;padding:2px 9px;font-size:14px;cursor:pointer;";
    b.onclick = fn;
    return b;
  }
  function td(css) {
    var x = document.createElement("td");
    x.style.cssText = css || "padding:6px 8px;border-bottom:1px solid #e5e7eb;";
    return x;
  }
  function tablaHTML(cols, filas) {
    var h = '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:6px;">' +
      '<thead><tr style="background:#f9fafb;">';
    cols.forEach(function (c) { h += '<th style="text-align:left;padding:6px;border-bottom:2px solid #1f6f53;">' + c + '</th>'; });
    h += '</tr></thead><tbody>';
    filas.forEach(function (f) {
      h += '<tr>';
      f.forEach(function (v) { h += '<td style="padding:5px 6px;border-bottom:1px solid #f3f4f6;">' + v + '</td>'; });
      h += '</tr>';
    });
    return h + '</tbody></table>';
  }

  // ---------- Pestañas ----------
  window.app.modo = function (m) {
    ["basico", "avanzado", "evm"].forEach(function (x) {
      var p = $("panel-" + (x === "evm" ? "evm" : x));
      if (p) p.classList.toggle("hidden", x !== m);
      var t = $("tab-" + x);
      if (t) t.classList.toggle("active", x === m);
    });
  };
  window.app.evmModo = function (m) {
    $("evm-estandar").classList.toggle("hidden", m !== "estandar");
    $("evm-actividad").classList.toggle("hidden", m !== "actividad");
    $("evm-tab-estandar").classList.toggle("active", m === "estandar");
    $("evm-tab-actividad").classList.toggle("active", m === "actividad");
  };

  // ---------- Tablas de entrada ----------
  window.app.addTarea = function (id, to, tm, tp, dur, pred, tipoDuracion) {
    if (tipoDuracion == null && $("tipo-duracion-basico")) {
      tipoDuracion = $("tipo-duracion-basico").value;
    }
    var body = $("tareas-body"), tr = document.createElement("tr");
    var c1 = td(); c1.appendChild(inp("text", id || "", "A"));
    if (tipoDuracion === "fija") {
      var c2 = td(); c2.appendChild(inp("number", dur != null ? dur : "", "", "right"));
      [c1, c2].forEach(function (c) { tr.appendChild(c); });
    } else {
      var c2 = td(); c2.appendChild(inp("number", to != null ? to : "", "", "right"));
      var c3 = td(); c3.appendChild(inp("number", tm != null ? tm : "", "", "right"));
      var c4 = td(); c4.appendChild(inp("number", tp != null ? tp : "", "", "right"));
      [c1, c2, c3, c4].forEach(function (c) { tr.appendChild(c); });
    }
    var c5 = td(); c5.appendChild(inp("text", pred || "", "A,B"));
    var c6 = td("padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:center;");
    c6.appendChild(delBtn(function () { tr.remove(); }));
    [c5, c6].forEach(function (c) { tr.appendChild(c); });
    body.appendChild(tr);
  };

  window.app.cambiarTipoDuracion = function (panel) {
    var select = $("tipo-duracion-" + panel);
    if (!select) return;
    var tipo = select.value;
    var thDur = $("th-dur-" + panel);
    var thProb = $("th-prob-" + panel);
    var thPes = $("th-pes-" + panel);
    var body = $("tareas-body");
    if (!body) return;

    // Cambiar headers
    if (tipo === "fija") {
      if (thDur) thDur.textContent = "Duración";
      if (thProb) thProb.style.display = "none";
      if (thPes) thPes.style.display = "none";
    } else {
      if (thDur) thDur.textContent = "t_opt";
      if (thProb) thProb.style.display = "";
      if (thPes) thPes.style.display = "";
    }

    // Ajustar filas existentes
    Array.prototype.forEach.call(body.rows, function (tr) {
      var inputs = tr.querySelectorAll("input");
      if (inputs.length < 2) return;
      if (tipo === "fija") {
        // Mantener solo la primera columna numérica (t_opt) como "Duración"
        // Ocultar las columnas t_prob y t_pes (inputs 2 y 3)
        if (inputs[2]) inputs[2].parentElement.style.display = "none";
        if (inputs[3]) inputs[3].parentElement.style.display = "none";
        inputs[1].placeholder = "Días";
      } else {
        if (inputs[2]) inputs[2].parentElement.style.display = "";
        if (inputs[3]) inputs[3].parentElement.style.display = "";
        inputs[1].placeholder = "";
      }
    });
  };

  window.app.cambiarTipoDuracionAvanzado = function () {
    var select = $("tipo-duracion-avanzado");
    if (!select) return;
    var tipo = select.value;
    var thDur = $("th-dur-av"), thProb = $("th-prob-av"), thPes = $("th-pes-av");
    if (thDur) thDur.textContent = tipo === "fija" ? "Duración" : "t_opt";
    if (thProb) thProb.style.display = tipo === "fija" ? "none" : "";
    if (thPes) thPes.style.display = tipo === "fija" ? "none" : "";
    var body = $("actividades-body");
    if (!body) return;
    Array.prototype.forEach.call(body.rows, function (tr) {
      var inputs = tr.querySelectorAll("input");
      if (inputs.length < 6) return;
      // Al pasar a PERT, si una fila nueva no tenía t_prob/t_pes, partir de
      // su duración para no enviar ceros que falseen la varianza.
      if (tipo === "pert") {
        if (inputs[4] && inputs[4].value === "") inputs[4].value = inputs[3].value;
        if (inputs[5] && inputs[5].value === "") inputs[5].value = inputs[3].value;
      }
      if (inputs[4]) inputs[4].parentElement.style.display = tipo === "fija" ? "none" : "";
      if (inputs[5]) inputs[5].parentElement.style.display = tipo === "fija" ? "none" : "";
      if (inputs[3]) inputs[3].placeholder = tipo === "fija" ? "Días" : "";
    });
  };

  window.app.addActividad = function (id, i, j, dur, tProb, tPes) {
    var tipo = $("tipo-duracion-avanzado") ? $("tipo-duracion-avanzado").value : "fija";
    var body = $("actividades-body"), tr = document.createElement("tr");
    var c1 = td(); c1.appendChild(inp("text", id || "", "A"));
    var c2 = td(); c2.appendChild(inp("number", i != null ? i : "", "", "right"));
    var c3 = td(); c3.appendChild(inp("number", j != null ? j : "", "", "right"));
    var c4 = td(); c4.appendChild(inp("number", dur != null ? dur : "", "", "right"));
    var c5 = td(); c5.appendChild(inp("number", tProb != null ? tProb : "", "", "right"));
    var c6 = td(); c6.appendChild(inp("number", tPes != null ? tPes : "", "", "right"));
    if (tipo === "fija") { c5.style.display = "none"; c6.style.display = "none"; }
    var c7 = td("padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:center;");
    c7.appendChild(delBtn(function () { tr.remove(); }));
    [c1,c2,c3,c4,c5,c6,c7].forEach(function (c) { tr.appendChild(c); });
    body.appendChild(tr);
  };

  window.app.addActividadEVM = function (nombre, pct, real, plan) {
    var body = $("evm-act-body"), tr = document.createElement("tr");
    var c1 = td(); c1.appendChild(inp("text", nombre || "", "A"));
    var c2 = td(); c2.appendChild(inp("number", pct != null ? pct : "", "", "right"));
    var c3 = td(); c3.appendChild(inp("number", real != null ? real : "", "", "right"));
    var c4 = td(); c4.appendChild(inp("number", plan != null ? plan : "", "", "right"));
    var c5 = td("padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:center;");
    c5.appendChild(delBtn(function () { tr.remove(); }));
    [c1,c2,c3,c4,c5].forEach(function (c) { tr.appendChild(c); });
    body.appendChild(tr);
  };

  window.app.initTablas = function () {
    var tipoDur = $("tipo-duracion-basico") ? $("tipo-duracion-basico").value : "pert";
    if ($("tareas-body") && $("tareas-body").rows.length === 0) {
      app.addTarea("A", 1, 1, 1, 1, "", tipoDur);
      app.addTarea("B", 1, 2, 3, 2, "A", tipoDur);
      app.addTarea("C", 3, 5, 7, 5, "B", tipoDur);
      app.addTarea("D", 2, 3, 4, 3, "B", tipoDur);
      app.addTarea("E", 4, 7, 10, 7, "C,D", tipoDur);
    }
    if ($("actividades-body") && $("actividades-body").rows.length === 0) {
      // En duración fija se ven 1, 2, 3, 6, 0, 0 días. Al pasar a PERT se
      // muestran valores optimista/probable/pesimista distintos para que la
      // varianza y la probabilidad no salgan 0/100 %.
      app.addActividad("A", 1, 2, 1, 2, 4);
      app.addActividad("B", 1, 3, 2, 4, 8);
      app.addActividad("C", 2, 4, 3, 5, 9);
      app.addActividad("D", 2, 5, 6, 10, 18);
      app.addActividad("B'", 3, 5, 0, 0, 0);
      app.addActividad("C'", 4, 5, 0, 0, 0);
    }
    app.cambiarTipoDuracionAvanzado();
    if ($("fecha-inicio-av") && !$("fecha-inicio-av").value) {
      var hoy = new Date();
      $("fecha-inicio-av").value = hoy.getFullYear() + "-" +
        String(hoy.getMonth() + 1).padStart(2, "0") + "-" +
        String(hoy.getDate()).padStart(2, "0");
    }
    if ($("evm-act-body") && $("evm-act-body").rows.length === 0) {
      app.addActividadEVM("A", 10, 100, 100);
      app.addActividadEVM("B", 20, 100, 100);
      app.addActividadEVM("C", 30, 30, 40);
      app.addActividadEVM("D", 20, 0, 66.67);
      app.addActividadEVM("E", 20, 0, 0);
    }
    app.generarTablaEVM();
  };

  // ---------- Dibujo PERT estilo apuntes (AOA) ----------
  window.app.dibujarPERT = function (r, canvasId) {
    var canvas = $(canvasId);
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var nodos = r.aoa_nodos || [], early = r.aoa_early || {}, last = r.aoa_last || {}, aristas = r.aoa_aristas || [];
    if (!nodos.length) return;

    var predReal = {};
    aristas.filter(function (a) { return !a.ficticia; }).forEach(function (a) {
      if (!predReal[a.v]) predReal[a.v] = [];
      predReal[a.v].push(a.u);
    });
    var niveles = {};
    function nivelDe(n) {
      if (niveles[n] !== undefined) return niveles[n];
      var preds = predReal[n] || [];
      var lv = preds.length ? Math.max.apply(null, preds.map(nivelDe)) + 1 : 0;
      niveles[n] = lv; return lv;
    }
    nodos.forEach(nivelDe);
    var maxNivel = Math.max.apply(null, Object.keys(niveles).map(function (k) { return niveles[k]; }));
    var porNivel = {};
    nodos.forEach(function (n) { var lv = niveles[n]; if (!porNivel[lv]) porNivel[lv] = []; porNivel[lv].push(n); });
    var maxRamas = 1;
    Object.keys(porNivel).forEach(function (lv) { if (porNivel[lv].length > maxRamas) maxRamas = porNivel[lv].length; });

    var R = 34, colGap = 105, rowGap = 95, mX = 55, mY = 55;
    var pos = {};
    Object.keys(porNivel).forEach(function (lv) {
      porNivel[lv].sort(function (a, b) { return (early[b] || 0) - (early[a] || 0); });
      porNivel[lv].forEach(function (n, i) { pos[n] = { x: mX + lv * colGap, y: mY + i * rowGap }; });
    });
    var w = canvas.parentElement.clientWidth || 900;
    canvas.width = Math.max(w, mX * 2 + maxNivel * colGap + R * 2 + 40);
    canvas.height = mY * 2 + (maxRamas - 1) * rowGap + R * 2 + 30;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    var fmt = function (v) { return Number(v) % 1 === 0 ? String(Number(v)) : Number(v).toFixed(1); };

    aristas.forEach(function (a) {
      var p0 = pos[a.u], p1 = pos[a.v]; if (!p0 || !p1) return;
      var dx = p1.x - p0.x, dy = p1.y - p0.y, lon = Math.sqrt(dx*dx+dy*dy) || 1;
      var ux = dx/lon, uy = dy/lon;
      var x1 = p0.x + ux*R, y1 = p0.y + uy*R, x2 = p1.x - ux*(R+6), y2 = p1.y - uy*(R+6);
      ctx.save();
      ctx.strokeStyle = a.critica ? "#dc2626" : (a.ficticia ? "#6b7280" : "#111827");
      ctx.lineWidth = a.critica ? 2.6 : (a.ficticia ? 1.4 : 2.0);
      ctx.setLineDash(a.ficticia ? [5,4] : []);
      ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = ctx.strokeStyle;
      var ang = Math.atan2(dy,dx);
      ctx.beginPath(); ctx.moveTo(x2,y2);
      ctx.lineTo(x2-9*Math.cos(ang-0.4), y2-9*Math.sin(ang-0.4));
      ctx.lineTo(x2-9*Math.cos(ang+0.4), y2-9*Math.sin(ang+0.4));
      ctx.closePath(); ctx.fill();
      var nx = -uy, ny = ux, xm = (x1+x2)/2, ym = (y1+y2)/2, off = 14;
      ctx.font = "bold 12px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      var color = a.critica ? "#dc2626" : (a.ficticia ? "#6b7280" : "#111827");
      function etq(txt, px, py) {
        ctx.fillStyle = "rgba(255,255,255,0.9)";
        var tw = ctx.measureText(txt).width + 8;
        ctx.fillRect(px-tw/2, py-8, tw, 16);
        ctx.fillStyle = color; ctx.fillText(txt, px, py);
      }
      etq(a.act, xm+nx*off, ym+ny*off);
      etq(fmt(a.dur), xm-nx*off, ym-ny*off);
      ctx.restore();
    });
    nodos.forEach(function (n) {
      var p = pos[n], ti = early[n]||0, ts = last[n]||0, H = ts-ti, d = R/Math.SQRT2;
      ctx.save();
      ctx.fillStyle = "#fff"; ctx.strokeStyle = "#111827"; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.arc(p.x,p.y,R,0,Math.PI*2); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = "#111827"; ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(p.x-d,p.y-d); ctx.lineTo(p.x+d,p.y+d);
      ctx.moveTo(p.x-d,p.y+d); ctx.lineTo(p.x+d,p.y-d);
      ctx.stroke();
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillStyle = "#111827";
      ctx.font = "bold 12px system-ui"; ctx.fillText(String(n), p.x, p.y-R*0.52);
      ctx.font = "11px system-ui"; ctx.textAlign = "right"; ctx.fillText(fmt(ti), p.x-R*0.42, p.y);
      ctx.textAlign = "left"; ctx.fillText(fmt(ts), p.x+R*0.42, p.y);
      ctx.fillStyle = "#dc2626"; ctx.textAlign = "center"; ctx.fillText(fmt(H), p.x, p.y+R*0.52);
      ctx.restore();
    });
  };

  window.app.dibujarGantt = function (r, canvasId) {
    var canvas = $(canvasId); if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var w = canvas.parentElement.clientWidth || 900;
    canvas.width = w; canvas.height = 50 + (r.tabla||[]).length*30;
    var h = canvas.height, fin = (r.gantt&&r.gantt.fin)||[0];
    var maxX = Math.max.apply(null, fin.concat([1])), scale = (w-120)/maxX, startX = 110;
    ctx.clearRect(0,0,w,h); ctx.font = "12px system-ui"; ctx.fillStyle = "#6b7280"; ctx.textAlign = "center";
    for (var i=0;i<=maxX;i++) ctx.fillText(String(i), startX+i*scale, 22);
    ctx.fillStyle="#e5e7eb";
    for (var i=0;i<=maxX;i++) ctx.fillRect(startX+i*scale, 34, 1, h-40);
    (r.tabla||[]).forEach(function (t,j) {
      var y = 44+j*30;
      ctx.fillStyle="#374151"; ctx.textAlign="right"; ctx.fillText(t.actividad||t.id, startX-10, y+8);
      ctx.fillStyle = (t.critica===true||t.CC==="Sí") ? "#dc2626" : "#2563eb";
      ctx.fillRect(startX+t.ES*scale, y+4, Math.max(2,(t.EF-t.ES)*scale), 18);
    });
  };

  // ---------- Cálculo planificador ----------
  window.app.calcPlanificador = function (m) {
    var msg = m === "avanzado" ? $("msgPlanZad") : $("msgPlan");
    msg.textContent = "Calculando…";

    if (m === "avanzado") {
      var usarPertAv = $("tipo-duracion-avanzado").value === "pert";
      var actividades = [];
      Array.prototype.forEach.call($("actividades-body").rows, function (tr) {
        var x = tr.querySelectorAll("input");
        if (x.length >= 6 && x[0].value.trim() && x[1].value !== "" && x[2].value !== "") {
          var act = {
            id: x[0].value.trim(),
            suceso_inicio: parseInt(x[1].value, 10),
            suceso_fin: parseInt(x[2].value, 10)
          };
          if (usarPertAv) {
            act.t_opt = parseFloat(x[3].value) || 0;
            act.t_prob = parseFloat(x[4].value) || 0;
            act.t_pes = parseFloat(x[5].value) || 0;
          } else {
            act.duracion = parseFloat(x[3].value) || 0;
          }
          actividades.push(act);
        }
      });
      if (!actividades.length) { msg.textContent = "Añade al menos una actividad."; return; }
      var fechaAv = $("fecha-inicio-av") ? $("fecha-inicio-av").value : "";
      fetch(apiUrl("/planificador/calcular"), { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({modo:"avanzado", actividades:actividades, usar_pert:usarPertAv, fecha_inicio:fechaAv}) })
        .then(function(res){ if(!res.ok) return res.text().then(function(t){throw new Error("HTTP "+res.status+": "+t);}); return res.json(); })
        .then(function(r){
          msg.textContent="";
          window.app._ultimoResultado = r;
          if (r.error) { $("resumen-plan-zad").innerHTML = '<div class="bad">'+r.mensaje+'</div>'; return; }
          var durZad = Number(r.duracion_proyecto)||0;
          var durTxt = Math.abs(durZad - Math.round(durZad)) < 1e-9 ? String(Math.round(durZad)) : durZad.toFixed(2);
          $("resumen-plan-zad").innerHTML = '<strong>Duración total:</strong> '+durTxt+' días laborables';
          $("duracion-zad").textContent = durTxt;
          app.dibujarPERT(r, "pert-avanzado");

          // Matriz de Zaderenko
          var nodos = r.nodos || [], matriz = r.matriz || {};
          var hm = '<table style="width:100%;border-collapse:collapse;font-size:12px;"><thead><tr><th></th>';
          nodos.forEach(function(n2){ hm += '<th style="padding:6px;border-bottom:2px solid #1f6f53;">'+n2+'</th>'; });
          hm += '</tr></thead><tbody>';
          nodos.forEach(function(n1){
            hm += '<tr><th style="padding:6px;border-bottom:1px solid #f3f4f6;">'+n1+'</th>';
            nodos.forEach(function(n2){
              var v = (matriz[n1]&&matriz[n1][n2])||"";
              hm += '<td style="padding:6px;border-bottom:1px solid #f3f4f6;">'+(v!==""?v:"—")+'</td>';
            });
            hm += '</tr>';
          });
          hm += '</tbody></table>';
          $("tabla-plan-zad").innerHTML = hm;

          // Holgura
          var holg = $("holgura-plan-av");
          if (holg) holg.innerHTML = tablaHTML(["Actividad","Nombre","dij","ti","tj","t*i","t*j","Hi","Hj","HTij","CC"],
            (r.tabla_holgura||[]).map(function(f){return [f.Actividad,f.Nombre,f.dij,f.ti,f.tj,f["t*i"],f["t*j"],f.Hi,f.Hj,f.HTij,f.CC==="CC"?'<span class="bad">CC</span>':f.CC];}));

          // Tiempos PERT
          var tp = $("pert-tiempos-av");
          if (tp) tp.innerHTML = tablaHTML(["Actividad","tm","to","tp","te","σ²"],
            (r.tabla_pert||[]).map(function(f){return [f.Actividad, f.tm, f.to, f.tp, Number(f.te).toFixed(2), Number(f.var).toFixed(3)];}));
          var trs = $("pert-resumen-av");
          if (trs) trs.innerHTML = '<strong>Camino crítico:</strong> '+r.camino_critico+' · <strong>Varianza:</strong> '+(r.varianza||0).toFixed(3)+' · <strong>σ:</strong> '+(r.sigma||0).toFixed(3);

          // Calendario: tabla simple con ti/tj/ti*/tj*
          var cal = $("calendario-plan-av");
          if (cal) cal.innerHTML = tablaHTML(["Actividad","ti (ES)","tj (EF)","t*i (LS)","t*j (LF)"],
            (r.tabla_holgura||[]).map(function(f){return [f.Nombre,f.ti,f.tj,f["t*i"],f["t*j"]];}));

          // Gantt
          var g = $("gantt-avanzado");
          if (g) {
            var ctx = g.getContext("2d"), w = g.parentElement.clientWidth||900;
            g.width=w; g.height=50+(r.tabla_holgura||[]).length*30;
            var h=g.height, maxX=Math.max(r.mu||1,1), scale=(w-120)/maxX;
            ctx.clearRect(0,0,w,h); ctx.font="12px system-ui"; ctx.fillStyle="#6b7280"; ctx.textAlign="center";
            for (var i=0;i<=maxX;i++){ ctx.fillText(String(i),110+i*scale,22); ctx.fillStyle="#e5e7eb"; ctx.fillRect(110+i*scale,34,1,h-40); ctx.fillStyle="#6b7280"; }
            (r.tabla_holgura||[]).forEach(function(f,j){
              var y=44+j*30; ctx.fillStyle="#374151"; ctx.textAlign="right"; ctx.fillText(f.Nombre,100,y+8);
              ctx.fillStyle=f.CC==="CC"?"#dc2626":"#2563eb";
              ctx.fillRect(110+f.ti*scale,y+4,Math.max(2,(f.tj-f.ti)*scale),18);
            });
          }

          // Probabilidad
          var pr = $("prob-resumen-av");
          if (pr) {
            var muNum = Number(r.mu) || 0;
            var muTxt = Math.abs(muNum - Math.round(muNum)) < 1e-9 ? String(Math.round(muNum)) : muNum.toFixed(2);
            pr.innerHTML = '<strong>μ = '+muTxt+'</strong> · σ² = '+(r.varianza||0).toFixed(3)+' · σ ≈ '+(r.sigma_tabla||0).toFixed(2);
            if (!(r.varianza > 0)) {
              var esPertAv = $("tipo-duracion-avanzado") && $("tipo-duracion-avanzado").value === "pert";
              var avisoVar = esPertAv
                ? 'σ² = 0: en las actividades críticas t_opt, t_prob y t_pes coinciden, por eso la duración es determinista y la probabilidad salta de 0 % a 100 % en μ. Introduce valores distintos en t_opt / t_prob / t_pes para obtener la curva PERT.'
                : 'Duración fija: la duración es determinista (σ² = 0). Para obtener probabilidades de cumplimiento, cambia el tipo de duración a PERT e introduce t_opt / t_prob / t_pes distintos.';
              pr.innerHTML += '<div class="small" style="margin-top:6px;color:#92400e;background:#fffbeb;border:1px solid #fde68a;border-radius:6px;padding:6px 8px;">' +
                avisoVar +
                '</div>';
            }
          }
          var pp = $("prob-plazos-av");
          if (pp) pp.innerHTML = tablaHTML(["Plazo T*","Fecha calendario","t = (T* − μ) / σ","P(t < T*)"],
            (r.tabla_plazos||[]).map(function(f){return [f["Plazo T*"],f["Fecha calendario"],f["t = (T* - μ) / σ"],f["P(t < T*)"]];}));
        })
        .catch(function(e){msg.textContent="Error: "+e.message;});
      return;
    }

    // Modo básico con PERT
    var usarPert = $("tipo-duracion-basico").value === "pert";
    var tareas = [];
    Array.prototype.forEach.call($("tareas-body").rows, function (tr) {
      var x = tr.querySelectorAll("input");
      if (x.length >= 5 && x[0].value.trim()) {
        var t = { id: x[0].value.trim(), predecesores: x[4].value.trim() };
        if (usarPert) {
          t.t_opt = parseFloat(x[1].value)||0; t.t_prob = parseFloat(x[2].value)||0; t.t_pes = parseFloat(x[3].value)||0;
        } else {
          var d = parseFloat(x[1].value)||0;
          t.duracion = d; t.t_opt = d; t.t_prob = d; t.t_pes = d;
        }
        tareas.push(t);
      }
    });
    if (!tareas.length) { msg.textContent = "Añade al menos una tarea."; return; }

    fetch(apiUrl("/planificador/calcular"), {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({ modo:"basico", tareas:tareas, usar_pert:usarPert, fecha_inicio:$("fecha-inicio").value })
    })
      .then(function(res){ if(!res.ok) return res.text().then(function(t){throw new Error("HTTP "+res.status+": "+t);}); return res.json(); })
      .then(function(r){
        msg.textContent="";
        window.app._ultimoResultado = r;
        if (r.error) { $("resumen-plan-basic").innerHTML = '<div class="bad">'+r.mensaje+'</div>'; return; }
        $("resumen-plan-basic").innerHTML = '<strong>Duración total:</strong> '+r.duracion_total+' días laborables · <strong>Fecha de fin:</strong> '+r.fecha_fin_proyecto;
        app.dibujarPERT(r,"pert-basico");
        app.dibujarGantt(r,"gantt-basico");

        // 2. Matriz + holgura
        var mH = '<div class="small">Filas: tiempo EARLY (ti) y suceso i · Columnas: suceso j · Última fila: tiempos LAST.</div>';
        mH += tablaHTML(["Actividad","Nombre","dij","ti","tj","t*i","t*j","Hi","Hj","HTij","CC"],
          (r.tabla_holgura||[]).map(function(f){return [f.Actividad,f.Nombre,f.dij,f.ti,f.tj,f["t*i"],f["t*j"],f.Hi,f.Hj,f.HTij,f.CC==="CC"?'<span class="bad">CC</span>':f.CC];}));
        $("holgura-plan-basic").innerHTML = mH;

        // 3. Tiempos esperados
        $("pert-tiempos-basic").innerHTML = tablaHTML(["Actividad","tm","to","tp","te","σ²"],
          (r.tabla_pert||[]).map(function(f){return [f.Actividad,f.tm,f.to,f.tp,f.te.toFixed(2),f.var.toFixed(3)];}));
        $("pert-resumen-basic").innerHTML = '<strong>Camino crítico:</strong> '+r.camino_critico+' · <strong>Varianza del camino crítico:</strong> '+(r.varianza||0).toFixed(3)+' · <strong>σ:</strong> '+(r.sigma||0).toFixed(3)+' días';

        // 4. Calendario
        $("calendario-plan-basic").innerHTML = tablaHTML(["Actividad","ES / Inicio temprano","EF / Fin temprano","LS / Inicio tardío","LF / Fin tardío"],
          (r.calendario||[]).map(function(f){return [f.Actividad,f.ES,f.EF,f.LS,f.LF];}));

        // 6. Probabilidad
        $("prob-resumen-basic").innerHTML = '<strong>μ = '+r.mu+'</strong> · σ² = '+(r.varianza||0).toFixed(3)+' · σ ≈ '+(r.sigma_tabla||0).toFixed(2);
        $("prob-resumen-basic").innerHTML += tablaHTML(["Duración (días)"].concat((r.resumen_prob&&r.resumen_prob[0])?Object.keys(r.resumen_prob[0]).filter(function(k){return k!=="Duración (días)";}):[]),
          (r.resumen_prob||[]).map(function(f){return Object.keys(f).map(function(k){return f[k];});}));
        $("prob-plazos-basic").innerHTML = tablaHTML(["Plazo T*","Fecha calendario","t = (T* − μ) / σ","P(t < T*)"],
          (r.tabla_plazos||[]).map(function(f){return [f["Plazo T*"],f["Fecha calendario"],f["t = (T* - μ) / σ"],f["P(t < T*)"]];}));
        $("prob-lectura-basic").innerHTML = 'Terminar con 2 días adicionales tiene una probabilidad del <strong>'+(r.prob_dos_dias||0).toFixed(0)+' %</strong>. Terminar en la fecha esperada tiene una probabilidad del 50 %.';
        if (!$("plazo-objetivo-basic").value) $("plazo-objetivo-basic").value = r.consulta_plazo_default;
      })
      .catch(function(e){msg.textContent="Error: "+e.message;});
  };

  window.app.consultarPlazo = function (sfx) {
    var target = $("prob-consulta-"+sfx);
    var plazo = parseFloat($("plazo-objetivo-"+sfx).value);
    if (isNaN(plazo)) { target.textContent = "Introduce un plazo."; return; }
    // Recalculamos localmente con los datos del resultado: necesitamos mu y sigma
    var r = window.app._ultimoResultado;
    if (!r) { target.textContent = "Calcula primero el proyecto."; return; }
    var mu = r.mu, sigma = r.sigma||0;
    var prob;
    if (sigma > 0) {
      var t = Math.trunc(((plazo-mu)/sigma)*100)/100;
      prob = app._normalCDF(t)*100;
    } else prob = plazo>=mu?100:0;
    target.textContent = "Probabilidad de éxito: " + prob.toFixed(2) + " %";
  };

  // ---------- EVM ----------
  window.app.generarTablaEVM = function () {
    var n = parseInt($("evm-num-per").value)||5;
    var bac = parseFloat($("evm-bac").value)||0;
    var planLin = $("evm-plan-lin").checked, realLin = $("evm-real-lin").checked, acLin = $("evm-ac-lin").checked;
    var body = $("evm-per-body"); body.innerHTML = "";
    for (var i=1;i<=n;i++) {
      var tr = document.createElement("tr");
      var p1=td(); p1.style.textAlign="right"; p1.textContent=String(i);
      var p2=td(); p2.appendChild(inp("number", planLin?Math.round(100/n*i*100)/100:0,"","right"));
      var p3=td(); p3.appendChild(inp("number", realLin?Math.round(100/n*i*100)/100:0,"","right"));
      var p4=td(); p4.appendChild(inp("number", acLin?Math.round(bac/n*i*100)/100:0,"","right"));
      [p1,p2,p3,p4].forEach(function(c){tr.appendChild(c);});
      body.appendChild(tr);
    }
  };

  window.app.calcEVM = function (modo) {
    if (modo === "estandar") {
      var periodos = [];
      Array.prototype.forEach.call($("evm-per-body").rows, function (tr,i) {
        var x = tr.querySelectorAll("input");
        periodos.push({ periodo:i+1, plan_pct:parseFloat(x[0].value)||0, real_pct:parseFloat(x[1].value)||0, ac:parseFloat(x[2].value)||0 });
      });
      fetch(apiUrl("/evm/estandar"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({bac:parseFloat($("evm-bac").value)||0,periodos:periodos})})
        .then(function(res){return res.json();})
        .then(function(m){renderMetricasEVM("evm-result-estandar",m);})
        .catch(function(e){$("evm-result-estandar").textContent="Error: "+e.message;});
    } else {
      var actividades = [], plan = {};
      Array.prototype.forEach.call($("evm-act-body").rows, function (tr) {
        var x = tr.querySelectorAll("input");
        var nombre = x[0].value.trim();
        actividades.push({ actividad:nombre, presupuesto_pct:parseFloat(x[1].value)||0, real_pct:parseFloat(x[2].value)||0 });
        plan[nombre] = parseFloat(x[3].value)||0;
      });
      fetch(apiUrl("/evm/actividad"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({bac:parseFloat($("evm-act-bac").value)||0,ac:parseFloat($("evm-act-ac").value)||0,actividades:actividades,plan_por_actividad:plan})})
        .then(function(res){return res.json();})
        .then(function(m){renderMetricasEVM("evm-result-actividad",m,true);})
        .catch(function(e){$("evm-result-actividad").textContent="Error: "+e.message;});
    }
  };

  function evmCell(v) {
    return (v === undefined || v === null) ? "—" : v;
  }

  function renderMetricasEVM(dest, m, porActividad) {
    var kpis = ["BAC","PV","EV","AC","SV","CV","SPI","CPI","EAC","ETC","VAC","TCPI"];
    var h = '<div class="grid">';
    kpis.forEach(function(k){
      var v = m[k];
      var esPct = (k==="SPI"||k==="CPI"||k==="TCPI");
      var txt = typeof v==="number" ? v.toLocaleString("es-ES",{minimumFractionDigits:esPct?3:2,maximumFractionDigits:esPct?3:2}) : evmCell(v);
      h += '<div class="kpi"><div class="v" style="font-size:18px">'+txt+'</div><div class="l">'+k+'</div></div>';
    });
    h += '</div>';
    if (m.interpretacion) h += '<div class="okbox" style="margin-top:10px">'+m.interpretacion.resumen+'</div>';
    if (m.conclusion) h += '<div class="okbox" style="margin-top:10px">'+m.conclusion+'</div>';
    if (porActividad && m.factor_tcpi) h += '<div class="small" style="margin-top:8px">Eficiencia requerida: multiplicar la eficiencia observada por <strong>'+m.factor_tcpi+'</strong>.</div>';
    if (porActividad) {
      h += tablaHTML(["Actividad","Coste planificado (€)","% Plan al control","% Real","PV (€)","EV (€)"],
        (m.filas||[]).map(function(f){return [evmCell(f.Actividad), evmCell(f["Coste Planificado"]), evmCell(f["Plan al control %"]), evmCell(f["Real %"]), evmCell(f.PV), evmCell(f.EV)];}));
      h += '<div class="small" style="margin-top:6px">El AC y los índices SV, CV, SPI y CPI se calculan sobre el total del proyecto, no por actividad.</div>';
    } else {
      h += tablaHTML(["Período","% Plan","% Real","PV (€)","EV (€)","AC (€)","SV (€)","CV (€)","SPI","CPI"],
        (m.filas||[]).map(function(f){return [evmCell(f.Periodo||f.Actividad), evmCell(f["Plan %"]!=null?f["Plan %"]:f["Plan al control %"]), evmCell(f["Real %"]), evmCell(f.PV), evmCell(f.EV), evmCell(f.AC), evmCell(f.SV), evmCell(f.CV), evmCell(f.SPI), evmCell(f.CPI)];}));
    }
    $(dest).innerHTML = h;
  }

  window.app.limpiarPlanificador = function () {
    $("tareas-body").innerHTML = ""; $("actividades-body").innerHTML = "";
    ["msgPlan","msgPlanZad","resumen-plan-basic","resumen-plan-zad","pert-tiempos-basic","pert-resumen-basic","calendario-plan-basic","prob-resumen-basic","prob-plazos-basic","prob-lectura-basic","holgura-plan-basic","tabla-plan-zad"].forEach(function(id){var e=$(id);if(e)e.innerHTML="";});
    ["pert-basico","gantt-basico","pert-avanzado","gantt-avanzado"].forEach(function(id){var e=$(id);if(e)e.getContext("2d").clearRect(0,0,e.width,e.height);});
    $("duracion-zad").textContent="—";
    app.initTablas();
  };

  // Guardar último resultado para la consulta rápida de plazos
  var _origCalc = window.app.calcPlanificador;
  window.app.calcPlanificador = function (m) {
    _origCalc(m);
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function(){app.initTablas();});
  else app.initTablas();
})();
