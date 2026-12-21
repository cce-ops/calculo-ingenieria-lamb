/* Préstamo francés y TAE */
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
  var res = null;

  window.app.Prestamo = function(){
    var b={c0:parseFloat($("c0").value)||0, tin:parseFloat($("tin").value)||0,
           m:parseInt($("m").value), anos:parseFloat($("anos").value)||0};
    fetch(apiUrl("/prestamo/calcular"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)})
      .then(function(r){return r.json();})
      .then(function(r){
        res=r;
        var items=[["Tipo efectivo Im",(r.im*100).toFixed(4)+" %"],["TAE",(r.tae*100).toFixed(2)+" %"],
          ["Cuota periódica a",fmt(r.cuota)+" €"],["Nº de periodos n",r.n],
          ["Total pagado (a×n)",fmt(r.total_pagado)+" €"],["Intereses totales",fmt(r.intereses_totales)+" €"]];
        $("resultados").innerHTML=items.map(function(x){return '<div class="metric"><div class="lbl">'+x[0]+'</div><div class="val">'+x[1]+'</div></div>';}).join("");
        var cap = r.capitalizacion===12?"mensual":(r.capitalizacion===4?"trimestral":"anual");
        $("equivalencia").innerHTML="TIN "+r.desglose.tin+" % nominal con capitalización "+cap+" (m = "+r.capitalizacion+") → <strong>TAE = "+(r.tae*100).toFixed(2)+" %</strong>. Es el tipo efectivo anual real; úsalo para comparar préstamos.";
        $("mostrar").max=Math.max(5,r.amortizacion.length-1);
        renderTabla(); renderGrafica();
      });
  };

  function renderTabla(){
    if(!res) return;
    var n=parseInt($("mostrar").value), filas=res.amortizacion.slice(0,n+1);
    var h='<table style="width:100%;border-collapse:collapse;font-size:11.5px;"><thead><tr>';
    Object.keys(filas[0]).forEach(function(k){h+='<th style="text-align:right;padding:5px;border-bottom:2px solid #1f6f53;">'+k+'</th>';});
    h+='</tr></thead><tbody>';
    filas.forEach(function(f){h+='<tr>';Object.keys(f).forEach(function(k){var v=f[k];h+='<td style="text-align:right;padding:4px 5px;border-bottom:1px solid #f3f4f6;">'+(v==null?"-":fmt(v))+'</td>';});h+='</tr>';});
    if(n>=res.amortizacion.length-1){var t=res.total;h+='<tr style="font-weight:700;background:#f9fafb;">';Object.keys(t).forEach(function(k){h+='<td style="text-align:right;padding:5px;border-top:2px solid #1f6f53;">'+(k==="Periodo r"?"TOTAL":fmt(t[k]))+'</td>';});h+='</tr>';}
    h+='</tbody></table>';
    $("tabla-amort").innerHTML=h;
    $("caption-tabla").textContent = n<res.amortizacion.length-1 ? ("Mostrando los primeros "+n+" de "+(res.amortizacion.length-1)+" periodos. En el periodo "+res.n+" la deuda queda en 0,00 €.") : "";
  }
  window.renderTabla=renderTabla;

  function renderGrafica(){
    var c=$("grafica"),ctx=c.getContext("2d"),w=c.width=c.parentElement.clientWidth||800,h=c.height=300;
    ctx.clearRect(0,0,w,h);
    var pts=res.amortizacion, maxR=Math.max.apply(null,pts.map(function(p){return p["Deuda pendiente Rr (€)"]||0;}))||1;
    var maxY=Math.max.apply(null,pts.map(function(p){return (p["Intereses Yr (€)"]||0)+(p["Capital Ar (€)"]||0);}))||1;
    var scaleY=220/maxY, scaleR=220/maxR, x0=50, base=h-30;
    ctx.strokeStyle="#e5e7eb";ctx.beginPath();ctx.moveTo(x0,10);ctx.lineTo(x0,base);ctx.lineTo(w-10,base);ctx.stroke();
    var dx=(w-70)/Math.max(1,pts.length-1);
    // Barras apiladas: capital verde + intereses rojo (overlay)
    pts.forEach(function(p,i){var x=x0+i*dx;
      var cap=(p["Capital Ar (€)"]||0)*scaleY, ints=(p["Intereses Yr (€)"]||0)*scaleY;
      ctx.fillStyle="rgba(44,160,44,0.7)";ctx.fillRect(x-6,base-cap,12,cap);
      ctx.fillStyle="rgba(214,39,40,0.7)";ctx.fillRect(x-6,base-cap-ints,12,ints);
    });
    // línea de deuda
    ctx.strokeStyle="#1f77b4";ctx.lineWidth=2.5;ctx.beginPath();
    pts.forEach(function(p,i){var x=x0+i*dx,y=base-(p["Deuda pendiente Rr (€)"]||0)*scaleR;if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);});
    ctx.stroke();
    ctx.fillStyle="#374151";ctx.font="11px system-ui";
    ctx.fillText("Deuda pendiente (azul) · Capital (verde) · Intereses (rojo)",x0,20);
  }

  window.calc=window.app.Prestamo;
  document.addEventListener("DOMContentLoaded",function(){window.calc();});
})();
