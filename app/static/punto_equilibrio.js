/* Punto de equilibrio */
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
  window.app.PuntoEquilibrio=function(){
    var b={cf:parseFloat($("cf").value)||0,p:parseFloat($("p").value)||0,cv:parseFloat($("cv").value)||0,
           bo:parseFloat($("bo").value)||0};
    fetch(apiUrl("/punto-equilibrio/calcular"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)})
      .then(function(r){return r.json();})
      .then(function(r){
        var items=[["Margen unitario Mu = p − cv",fmt(r.mu)+" €"]];
        if(r.pe!=null){items.push(["Punto de equilibrio PE",fmt(r.pe)+" uds/año"],["Ingresos en PE",fmt(r.ingresos_pe)+" €"],["Costes variables en PE",fmt(r.costes_variables_pe)+" €"]);}
        else items.push(["Punto de equilibrio PE","No alcanzable"],["Ingresos en PE","—"],["Costes variables en PE","—"]);
        $("resultados").innerHTML=items.map(function(x){return '<div class="metric"><div class="lbl">'+x[0]+'</div><div class="val">'+x[1]+'</div></div>';}).join("");
        if(r.pe_objetivo!=null){
          $("objetivo").innerHTML='<div class="grid"><div class="metric"><div class="lbl">PE con beneficio '+fmt(r.desglose.bo)+' €</div><div class="val">'+fmt(r.pe_objetivo)+' uds/año</div></div><div class="metric"><div class="lbl">Ingresos necesarios en PE objetivo</div><div class="val">'+fmt(r.ingresos_pe_objetivo)+' €</div></div></div>';
        } else $("objetivo").innerHTML="";
        $("aviso").innerHTML = r.no_alcanzable ? '<div class="cert-bad">El coste variable unitario es ≥ al precio de venta: margen nulo o negativo, nunca se cubre el punto de equilibrio.</div>' : '';
      });
  };
  window.calc=window.app.PuntoEquilibrio;
  document.addEventListener("DOMContentLoaded",function(){window.calc();});
})();
