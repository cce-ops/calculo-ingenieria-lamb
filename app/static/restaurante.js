/* Costes de ingeniería — Restaurante Can Magarola */
(function(){
  var $ = function(id){return document.getElementById(id);};
  window.app = window.app || {};
  var IN_LTI = window.sessionToken !== "demo";
  var base = IN_LTI ? "/tools" : "/demo";
  function apiUrl(path) {
    if (!IN_LTI) return base + path;
    return base + path + (path.indexOf("?") >= 0 ? "&" : "?") + "session=" + encodeURIComponent(window.sessionToken || "");
  }
  var ids=["S","ss_pct","ocd","h","h_prod","trabajadores","indirectos","precio_adulto","precio_infantil","coste_adulto","coste_infantil","pct_adulto","pct_infantil","dias","inversion"];
  var fmt=function(v){return Number(v).toLocaleString("es-ES",{minimumFractionDigits:2,maximumFractionDigits:2});};
  function m(items){return items.map(function(x){return '<div class="metric"><div class="lbl">'+x[0]+'</div><div class="val">'+x[1]+'</div></div>';}).join("");}
  window.app.Restaurante=function(){
    var b={};ids.forEach(function(id){b[id]=parseFloat($(id).value)||0;});
    fetch(apiUrl("/restaurante/calcular"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)})
      .then(function(r){return r.json();})
      .then(function(r){
        $("r1").innerHTML=m([["PHD",fmt(r.phd)+" €/h"],["SS patronal",fmt(r.ss_eur)+" €"],["Coste directo total ("+b.trabajadores+" trab.)",fmt(r.coste_directo_total)+" €"],["δ",r.delta.toFixed(2)]]);
        $("r2").innerHTML=m([["δ (indirectos/directos)",r.delta.toFixed(2)]]);
        $("r3").innerHTML=m([["α = H / productivas",r.alfa.toFixed(2)],["PHT",fmt(r.pht)+" €/h"]]);
        $("r4").innerHTML=m([["Margen medio",fmt(r.margen_medio)+" €/menú"],["Coste fijo diario",fmt(r.cf_diario)+" €"],["PE diario",fmt(r.pe_diario)+" menús"]])+
          '<p class="small">Según proporción: Adulto ≈ '+r.menus_adulto_pe+' / Infantil ≈ '+r.menus_infantil_pe+' por día.</p>';
        $("r5").innerHTML=m([["Beneficio máximo / día",fmt(r.beneficio_max_diario)+" €"],["Beneficio máximo / año",fmt(r.beneficio_max_anual)+" €"]]);
        $("r6").innerHTML=m([["Impuesto Sociedades (25 %)",fmt(r.impuesto_anual)+" €"],["Beneficio neto",fmt(r.beneficio_neto)+" €"]]);
        $("r7").innerHTML=m([["PE anual (menús)",r.pe_anual],["PR (años)",r.pr_anual],["PE vs PR","Distintos"]])+
          '<p class="small">PE: equilibrio operativo sin inversión inicial. PR: recuperar '+fmt(b.inversion)+' € de inversión (~'+r.pr_anual+' años). El PE es mucho menor porque no incluye el desembolso inicial.</p>';
        $("resumen").innerHTML=m([["PHD",fmt(r.phd)+" €/h"],["δ",r.delta.toFixed(2)],["PE diario",fmt(r.pe_diario)+" menús"]]);
      });
  };
  window.calc=window.app.Restaurante;
  document.addEventListener("DOMContentLoaded",function(){window.calc();});
})();
