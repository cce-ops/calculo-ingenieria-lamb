/* PHD y Tarifa Final — demo */
(function(){
  var $ = function(id){return document.getElementById(id);};
  window.app = window.app || {};
  var IN_LTI = window.sessionToken !== "demo";
  var base = IN_LTI ? "/tools" : "/demo";
  function apiUrl(path) {
    if (!IN_LTI) return base + path;
    return base + path + (path.indexOf("?") >= 0 ? "&" : "?") + "session=" + encodeURIComponent(window.sessionToken || "");
  }
  var fmt = function(v){return Number(v).toLocaleString("es-ES",{minimumFractionDigits:2,maximumFractionDigits:2});};

  window.app.PhdTarifa = function calcularPhD(){
    var b = {
      S:parseFloat($("S").value)||0, ss_pct:parseFloat($("ss_pct").value)||0,
      ocd:parseFloat($("ocd").value)||0, h:parseFloat($("h").value)||1,
      alfa:parseFloat($("alfa").value)||1, delta:parseFloat($("delta").value)||0,
      m:parseFloat($("m").value)||0, tis:parseFloat($("tis").value)||0,
      iva:parseFloat($("iva").value)||0
    };
    fetch(apiUrl("/phd-tarifa/calcular"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)})
      .then(function(r){return r.json();})
      .then(function(r){
        var items=[["Aportación patronal SS",fmt(r.ss)+" €"],["PHD",fmt(r.phd)+" €/h"],
          ["PHT",fmt(r.pht)+" €/h"],["Tarifa SIN IVA",fmt(r.tarifa_sin_iva)+" €/h"],
          ["Beneficio B = m·PHT",fmt(r.beneficio)+" €/h"],["Impuesto Sociedades",fmt(r.is)+" €/h"],
          ["Tarifa CON IVA",fmt(r.tarifa_con_iva)+" €/h"],["Coste directo total",fmt(r.coste_directo_total)+" €/año"]];
        $("resultados").innerHTML = items.map(function(x){return '<div class="metric"><div class="lbl">'+x[0]+'</div><div class="val">'+x[1]+'</div></div>';}).join("");
        var d=r.desglose;
        $("desglose").innerHTML = "<strong>PHD</strong> = ("+fmt(d.S)+" + "+fmt(d.ss)+" + "+fmt(d.ocd)+") / "+d.h+" = <strong>"+fmt(r.phd)+" €/h</strong><br>"+
          "<strong>PHT</strong> = (1 + "+d.delta+") × "+d.alfa+" × "+fmt(r.phd)+" = <strong>"+fmt(r.pht)+" €/h</strong><br>"+
          "<strong>Tarifa sin IVA</strong> = "+fmt(r.pht)+" × [1 + "+(d.m/100).toFixed(2)+"(1 + "+(d.tis/100).toFixed(2)+")] = "+fmt(r.pht)+" + "+fmt(r.beneficio)+" + "+fmt(r.is)+" = <strong>"+fmt(r.tarifa_sin_iva)+" €/h</strong><br>"+
          "<strong>Tarifa con IVA</strong> = "+fmt(r.tarifa_sin_iva)+" × (1 + "+(d.iva/100).toFixed(2)+") = <strong>"+fmt(r.tarifa_con_iva)+" €/h</strong>";
      });
  };
  window.calc = window.app.PhdTarifa;
  document.addEventListener("DOMContentLoaded",function(){window.calc();});
})();
