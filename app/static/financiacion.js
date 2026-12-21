/* Financiación y VAN con préstamo */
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
  function metricas(items){return items.map(function(x){return '<div class="metric"><div class="lbl">'+x[0]+'</div><div class="val">'+x[1]+'</div></div>';}).join("");}
  window.app.Financiacion=function(){
    var b={c0:parseFloat($("c0").value)||0,tin:parseFloat($("tin").value)||0,
           n_anios:parseInt($("n_anios").value)||1,tmar:parseFloat($("tmar").value)||0,
           flujo_anual:parseFloat($("flujo_anual").value)||0,anios_op:parseInt($("anios_op").value)||1};
    fetch(apiUrl("/financiacion/calcular"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)})
      .then(function(r){return r.json();})
      .then(function(r){
        $("cuota").innerHTML=metricas([["Cuota anual constante (a)",fmt(r.cuota)+" €"]])+
          '<p class="small">Fórmula: a = C₀·Im / [1−(1+Im)⁻ⁿ] = '+fmt(r.desglose.c0)+' · '+(r.coste_prestamo).toFixed(2)+' / [1−(1+'+(r.coste_prestamo).toFixed(2)+')⁻'+r.desglose.n+'] = '+fmt(r.cuota)+' €</p>';
        var f=r.amortizacion;
        var Html='<table style="width:100%;border-collapse:collapse;font-size:11.5px;"><thead><tr>';
        Object.keys(f[0]).forEach(function(k){Html+='<th style="text-align:right;padding:5px;border-bottom:2px solid #1f6f53;">'+k+'</th>';});
        Html+='</tr></thead><tbody>';
        f.forEach(function(row){Html+='<tr>';Object.keys(row).forEach(function(k){var v=row[k];Html+='<td style="text-align:right;padding:4px 5px;border-bottom:1px solid #f3f4f6;">'+(v==null?"-":fmt(v))+'</td>';});Html+='</tr>';});
        var t=r.total;Html+='<tr style="font-weight:700;background:#f9fafb;">';Object.keys(t).forEach(function(k){Html+='<td style="text-align:right;padding:5px;border-top:2px solid #1f6f53;">'+(k==="Periodo r"?"TOTAL":fmt(t[k]))+'</td>';});Html+='</tr></tbody></table>';
        $("amort").innerHTML=Html;
        $("flujo").innerHTML=metricas([["Flujo operativo anual",fmt(r.desglose.flujo_anual)+" €"],["Cuota del préstamo","-"+fmt(r.cuota)+" €"],["Flujo neto anual con financiación",fmt(r.flujo_neto_con)+" €"]])+
          (r.flujo_neto_con<0?'<div class="cert-bad">El flujo neto es negativo: el proyecto no cubre la cuota con los ingresos operativos.</div>':'');
        $("vanes").innerHTML=metricas([["VAN sin financiación",fmt(r.van_sin)+" €"],["VAN con financiación",fmt(r.van_con)+" €"],["Δ VAN (Con − Sin)",fmt(r.diferencia)+" €"]])+
          '<p class="small">'+(r.diferencia>0?'El préstamo <strong>mejora</strong> el VAN → conviene pedir crédito.':(r.diferencia<0?'El préstamo <strong>empeora</strong> el VAN → mejor pagar al contado.':'Ambos dan igual VAN → indiferente.'))+'</p>';
        $("conclusion").innerHTML=r.conclusion;
        $("comparativa").innerHTML=metricas([["TIR de referencia del proyecto",(r.tir_proyecto*100).toFixed(2)+" %"],["Coste de la financiación (TIN)",r.desglose.tin.toFixed(1)+" %"]]);
        $("recomendacion").innerHTML=r.recomendacion;
        var c=$("grafica"),ctx=c.getContext("2d"),w=c.width=c.parentElement.clientWidth||800,h=c.height=250;
        ctx.clearRect(0,0,w,h);
        var max=Math.max(Math.abs(r.van_sin),Math.abs(r.van_con),1),base=h-30;
        ctx.strokeStyle="#e5e7eb";ctx.beginPath();ctx.moveTo(40,10);ctx.lineTo(40,base);ctx.lineTo(w-10,base);ctx.stroke();
        [["Sin financiación",r.van_sin,"#2ecc71"],["Con financiación",r.van_con,"#e74c3c"]].forEach(function(x,i){
          var bw=90,x0=110+i*180,alto=(Math.abs(x[1])/max)*160;
          ctx.fillStyle=x[2];ctx.fillRect(x0,base-alto,bw,alto);
          ctx.fillStyle="#374151";ctx.font="12px system-ui";ctx.textAlign="center";
          ctx.fillText(x[0],x0+bw/2,h-10);ctx.fillText(fmt(x[1])+" €",x0+bw/2,base-alto-6);
        });
      });
  };
  window.calc=window.app.Financiacion;
  document.addEventListener("DOMContentLoaded",function(){window.calc();});
})();
