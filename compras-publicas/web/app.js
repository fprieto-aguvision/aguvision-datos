/* ¿Cómo compra el Estado? · Lógica de la página
   Lee compras.json (capa oro, desde GitHub con respaldo local) y calcula todo en el navegador del visitante.
   No necesita servidor: funciona como archivo estático en Netlify. */
(function () {
  "use strict";

  const estado = { anio: null, region: -1, rubro: -1 };
  let D = null;          // datos cargados
  const graficos = {};   // instancias de ECharts

  // ---------- formato ----------
  const fmt0 = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
  const fmt1 = new Intl.NumberFormat("es-CL", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const pct = (a, b) => (b ? (a / b) * 100 : 0);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const fechaLarga = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("es-CL", { day: "numeric", month: "long", year: "numeric" });
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const MESES_LARGO = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];
  // Hasta dónde llega el año en curso: usa meta.fecha_corte (AAAA-MM-DD) si viene; si no, el último mes.
  function corte(largo) {
    const fc = D.meta.fecha_corte;
    if (fc) {
      const [, m, d] = fc.split("-").map(Number);
      return largo ? "el " + d + " de " + MESES_LARGO[m - 1] : d + " " + MESES[m - 1];
    }
    const m = D.meta.meses_anio_en_curso;
    return largo ? MESES_LARGO[m - 1] : MESES[m - 1];
  }

  // ---------- carga ----------
  // En producción lee el JSON que la actualización diaria deja en GitHub (no requiere redeploy en Netlify).
  // Si falla, o si se abre en localhost, usa la copia local datos/compras.json.
  const URL_REMOTA = "https://raw.githubusercontent.com/fprieto-aguvision/aguvision-datos/main/compras-publicas/web/datos/compras.json";
  const URL_LOCAL = "datos/compras.json";
  const esLocal = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
  const leer = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  (esLocal ? leer(URL_LOCAL) : leer(URL_REMOTA).catch(() => leer(URL_LOCAL)))
    .then((json) => { D = json; iniciar(); })
    .catch((e) => {
      document.getElementById("cifraResumen").textContent =
        "No se pudieron cargar los datos (" + e.message + "). Si abriste el archivo con doble clic, usa un servidor local: ver README.";
    });

  function iniciar() {
    const m = D.meta;
    document.getElementById("txtPeriodo").textContent = m.periodo;
    document.getElementById("txtActualizado").textContent = fechaLarga(m.actualizado);
    document.getElementById("txtFuente").textContent = m.fuente;
    if (!m.es_ejemplo) document.querySelector(".aviso-ejemplo").remove();

    // Año por defecto: el último año completo
    const completos = D.dim.anio.filter((a) => a !== m.anio_en_curso);
    estado.anio = completos[completos.length - 1];

    leerUrl();
    armarFiltros();
    armarPestanas();
    armarTema();
    document.getElementById("btnCsv").addEventListener("click", descargarCsv);
    window.addEventListener("resize", () => Object.values(graficos).forEach((g) => g.resize()));
    render();
  }

  // ---------- filtros (se guardan en la URL para poder compartir una vista) ----------
  function leerUrl() {
    const p = new URLSearchParams(location.hash.slice(1));
    const a = +p.get("anio");
    if (D.dim.anio.includes(a)) estado.anio = a;
    const r = D.dim.region.findIndex((x) => x.cod === p.get("region"));
    if (r >= 0) estado.region = r;
    const u = +p.get("rubro");
    if (p.has("rubro") && D.dim.rubro[u]) estado.rubro = u;
  }
  function escribirUrl() {
    const p = new URLSearchParams();
    p.set("anio", estado.anio);
    if (estado.region >= 0) p.set("region", D.dim.region[estado.region].cod);
    if (estado.rubro >= 0) p.set("rubro", estado.rubro);
    try { history.replaceState(null, "", "#" + p.toString()); } catch (e) { /* marco sin historial */ }
  }

  function armarFiltros() {
    const cont = document.getElementById("fAnio");
    D.dim.anio.forEach((a) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.setAttribute("role", "radio"); b.dataset.anio = a;
      b.textContent = a === D.meta.anio_en_curso ? a + "*" : a;
      if (a === D.meta.anio_en_curso) b.title = "Año en curso, enero a " + corte(false);
      b.addEventListener("click", () => { estado.anio = a; render(); });
      cont.appendChild(b);
    });
    const fr = document.getElementById("fRegion");
    fr.innerHTML = '<option value="-1">Todo Chile</option>' +
      D.dim.region.map((r, i) => `<option value="${i}">${r.nombre}</option>`).join("");
    fr.addEventListener("change", () => { estado.region = +fr.value; render(); });
    const fu = document.getElementById("fRubro");
    fu.innerHTML = '<option value="-1">Todos los rubros</option>' +
      D.dim.rubro.map((r, i) => `<option value="${i}">${r}</option>`).join("");
    fu.addEventListener("change", () => { estado.rubro = +fu.value; render(); });
    document.getElementById("btnLimpiar").addEventListener("click", () => {
      estado.region = -1; estado.rubro = -1; render();
    });
  }

  function sincronizarFiltros() {
    document.querySelectorAll("#fAnio .chip").forEach((c) =>
      c.setAttribute("aria-checked", String(+c.dataset.anio === estado.anio)));
    document.getElementById("fRegion").value = estado.region;
    document.getElementById("fRubro").value = estado.rubro;
  }

  // ---------- pestañas ----------
  function armarPestanas() {
    const tabs = document.querySelectorAll('.pestanas [role="tab"]');
    tabs.forEach((t) => t.addEventListener("click", () => {
      tabs.forEach((x) => x.setAttribute("aria-selected", String(x === t)));
      document.querySelectorAll(".panel").forEach((p) => { p.hidden = p.id !== "panel-" + t.dataset.tab; });
      Object.values(graficos).forEach((g) => g.resize());
    }));
  }

  // ---------- tema claro / oscuro ----------
  function armarTema() {
    const btn = document.getElementById("btnTema");
    let guardado = null;
    try { guardado = localStorage.getItem("tema"); } catch (e) { /* navegador sin almacenamiento */ }
    if (guardado) document.documentElement.dataset.theme = guardado;
    btn.addEventListener("click", () => {
      const nuevo = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      document.documentElement.dataset.theme = nuevo;
      try { localStorage.setItem("tema", nuevo); } catch (e) { /* sin almacenamiento */ }
      btn.setAttribute("aria-label", nuevo === "light" ? "Cambiar a tema oscuro" : "Cambiar a tema claro");
      Object.keys(graficos).forEach((k) => { graficos[k].dispose(); delete graficos[k]; });
      render();
    });
  }

  // ---------- agregación sobre el cubo ----------
  // cubo: [anio, region, rubro, tipo, tamano, monto, ordenes] (índices a D.dim)
  function filas(f) {
    const ia = f.anio != null ? D.dim.anio.indexOf(f.anio) : -1;
    return D.cubo.filter((r) =>
      (ia < 0 || r[0] === ia) &&
      (f.region == null || f.region < 0 || r[1] === f.region) &&
      (f.rubro == null || f.rubro < 0 || r[2] === f.rubro));
  }
  function sumar(rows, clave) {
    const out = {};
    rows.forEach((r) => {
      const k = clave ? clave(r) : "_";
      const o = out[k] || (out[k] = { monto: 0, ordenes: 0, montoPyme: 0, ordPyme: 0, montoTD: 0, montoSin: 0 });
      o.monto += r[5]; o.ordenes += r[6];
      if (r[4] === 0) { o.montoPyme += r[5]; o.ordPyme += r[6]; }
      else if (r[4] === IDX_SIN) o.montoSin += r[5];
      if (r[3] === IDX_TD) o.montoTD += r[5];
    });
    return out;
  }
  let IDX_TD = -1;
  let IDX_SIN = -1;   // "Sin clasificar": personas naturales y RUT que no están en la nómina del SII

  // ---------- render general ----------
  function render() {
    IDX_TD = D.dim.tipo.indexOf("Trato directo");
    IDX_SIN = D.dim.tamano.indexOf("Sin clasificar");
    sincronizarFiltros();
    escribirUrl();
    const f = { anio: estado.anio, region: estado.region, rubro: estado.rubro };
    const actual = sumar(filas(f))._ || { monto: 0, ordenes: 0, montoPyme: 0, ordPyme: 0, montoTD: 0 };
    const ia = D.dim.anio.indexOf(estado.anio);
    const comparable = estado.anio !== D.meta.anio_en_curso && ia > 0;
    const previo = comparable ? sumar(filas({ ...f, anio: D.dim.anio[ia - 1] }))._ : null;

    renderResumen(actual);
    renderKpis(actual, previo);
    renderMensual();
    renderTipo(f);
    renderTrato();
    renderRubro(f);
    renderRegion(f);
    renderTabla(f);
    renderCuadre();
  }

  function contexto() {
    const partes = [];
    if (estado.region >= 0) partes.push("en la región " + (D.dim.region[estado.region].cod === "RM" ? "Metropolitana" : "de " + D.dim.region[estado.region].nombre));
    if (estado.rubro >= 0) partes.push("en " + D.dim.rubro[estado.rubro].toLowerCase());
    return partes.length ? " " + partes.join(" y ") : "";
  }
  function etiquetaAnio() {
    return estado.anio === D.meta.anio_en_curso
      ? "entre enero y " + corte(true) + " de " + estado.anio
      : "en " + estado.anio;
  }

  function renderResumen(a) {
    const el = document.getElementById("cifraResumen");
    if (!a.monto) { el.textContent = "No hay compras para esta combinación de filtros."; return; }
    const pm = Math.round(pct(a.montoPyme, a.monto));
    const po = Math.round(pct(a.ordPyme, a.ordenes));
    el.innerHTML = `De cada 100 dólares que gastó el Estado ${etiquetaAnio()}${contexto()}, <strong>${pm}</strong> fueron a micro, pequeñas y medianas empresas. Esas mismas empresas recibieron <strong>${po} de cada 100</strong> órdenes de compra.`;
  }

  function variacion(actual, previo, tipo) {
    if (previo == null) return '<span>Sin comparación</span>';
    if (tipo === "pp") {
      const d = actual - previo;
      return `<span class="${d >= 0 ? "sube" : "baja"}">${d >= 0 ? "+" : ""}${fmt1.format(d)} pp</span> vs ${estado.anio - 1}`;
    }
    const d = pct(actual - previo, previo);
    return `<span class="${d >= 0 ? "sube" : "baja"}">${d >= 0 ? "+" : ""}${fmt1.format(d)}%</span> vs ${estado.anio - 1}`;
  }

  function renderKpis(a, p) {
    const pmA = pct(a.montoPyme, a.monto), tdA = pct(a.montoTD, a.monto);
    const items = [
      { e: "Monto transado", v: fmt0.format(a.monto), u: "US$ M", var: variacion(a.monto, p && p.monto) },
      { e: "Órdenes de compra", v: fmt0.format(a.ordenes), u: "", var: variacion(a.ordenes, p && p.ordenes) },
      { e: "Monto que va a mipymes", v: fmt1.format(pmA), u: "%", var: variacion(pmA, p && pct(p.montoPyme, p.monto), "pp") },
      { e: "Monto por trato directo", v: fmt1.format(tdA), u: "%", var: variacion(tdA, p && pct(p.montoTD, p.monto), "pp") },
    ];
    document.getElementById("kpis").innerHTML = items.map((k) => `
      <div class="kpi">
        <p class="kpi-etiqueta">${k.e}</p>
        <p class="kpi-valor">${k.v}<span class="kpi-unidad">${k.u}</span></p>
        <p class="kpi-var">${k.var}</p>
      </div>`).join("");
    document.getElementById("notaKpi").textContent = estado.anio === D.meta.anio_en_curso
      ? `${estado.anio}* es el año en curso (enero a ${corte(false)}), por eso no se compara con el año anterior.`
      : "Variación contra el año anterior completo. pp: puntos porcentuales.";
  }

  // ---------- ECharts: opciones base del tema ----------
  function base() {
    return {
      textStyle: { fontFamily: "Inter, system-ui, sans-serif", color: css("--ink-muted") },
      animationDuration: 400,
      grid: { left: 20, right: 24, top: 36, bottom: 8, containLabel: true },
      tooltip: {
        backgroundColor: css("--surface-2"), borderColor: css("--border"),
        textStyle: { color: css("--ink"), fontSize: 13 }, confine: true,
      },
      legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 12, textStyle: { color: css("--ink-muted") } },
    };
  }
  const ejeValor = (extra) => Object.assign({
    type: "value", axisLabel: { color: css("--ink-subtle"), formatter: (v) => fmt0.format(v) },
    splitLine: { lineStyle: { color: css("--border") } }, axisLine: { show: false },
  }, extra || {});
  const ejeCat = (data, extra) => Object.assign({
    type: "category", data, axisTick: { show: false },
    axisLine: { lineStyle: { color: css("--border") } }, axisLabel: { color: css("--ink-muted") },
  }, extra || {});
  function grafico(id) {
    if (!graficos[id]) graficos[id] = echarts.init(document.getElementById(id), null, { renderer: "svg" });
    return graficos[id];
  }
  const tipMonto = (v) => "US$ " + fmt1.format(v) + " M";

  // ---------- Panorama: serie mensual ----------
  function renderMensual() {
    // mensual: [anio, mes, region, tamano, monto, ordenes]. No tiene rubro.
    const etiquetas = [], pyme = [], grande = [], sin = [];
    const mapa = new Map();
    D.mensual.forEach((r) => {
      if (estado.region >= 0 && r[2] !== estado.region) return;
      const k = r[0] * 100 + r[1];
      const o = mapa.get(k) || { p: 0, g: 0, s: 0 };
      if (r[3] === 0) o.p += r[4]; else if (r[3] === IDX_SIN) o.s += r[4]; else o.g += r[4];
      mapa.set(k, o);
    });
    [...mapa.keys()].sort((a, b) => a - b).forEach((k) => {
      const anio = D.dim.anio[Math.floor(k / 100)], mes = k % 100;
      etiquetas.push(MESES[mes - 1] + " " + String(anio).slice(2));
      pyme.push(+mapa.get(k).p.toFixed(1)); grande.push(+mapa.get(k).g.toFixed(1)); sin.push(+mapa.get(k).s.toFixed(1));
    });
    document.getElementById("notaMensual").textContent =
      estado.rubro >= 0 ? "Este gráfico no se filtra por rubro en esta versión." : "";
    const sup = css("--surface-1");
    grafico("chMensual").setOption(Object.assign(base(), {
      tooltip: Object.assign(base().tooltip, { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: tipMonto }),
      xAxis: ejeCat(etiquetas, { axisLabel: { color: css("--ink-subtle"), interval: 5 } }),
      yAxis: ejeValor(),
      series: [
        { name: "MiPyme", type: "bar", stack: "t", data: pyme, itemStyle: { color: css("--serie-1"), borderColor: sup, borderWidth: 1 }, barCategoryGap: "20%" },
        { name: "Grandes empresas", type: "bar", stack: "t", data: grande, itemStyle: { color: css("--serie-2"), borderColor: sup, borderWidth: 1 } },
      ].concat(IDX_SIN >= 0 ? [
        { name: "Sin clasificar", type: "bar", stack: "t", data: sin, itemStyle: { color: css("--serie-sin"), borderColor: sup, borderWidth: 1 } },
      ] : []),
    }), true);
  }

  // ---------- Cómo se compra ----------
  function renderTipo(f) {
    const g = sumar(filas(f), (r) => r[3]);
    const datos = D.dim.tipo.map((t, i) => ({ t, v: g[i] ? g[i].monto : 0 })).sort((a, b) => a.v - b.v);
    document.getElementById("subTipo").textContent = "US$ millones, " + estado.anio + (estado.anio === D.meta.anio_en_curso ? " (enero a " + corte(false) + ")" : "");
    grafico("chTipo").setOption(Object.assign(base(), {
      legend: { show: false },
      grid: { left: 20, right: 60, top: 8, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "item", valueFormatter: tipMonto }),
      xAxis: ejeValor(), yAxis: ejeCat(datos.map((d) => d.t)),
      series: [{ name: "Monto", type: "bar", data: datos.map((d) => +d.v.toFixed(1)), barMaxWidth: 26,
        itemStyle: { color: css("--serie-1"), borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => fmt0.format(p.value) } }],
    }), true);
  }

  function renderTrato() {
    const f = { region: estado.region, rubro: estado.rubro };
    const g = sumar(filas(f), (r) => r[0]);
    const anios = D.dim.anio.map((a) => (a === D.meta.anio_en_curso ? a + "*" : String(a)));
    const valores = D.dim.anio.map((_, i) => (g[i] ? +pct(g[i].montoTD, g[i].monto).toFixed(1) : null));
    grafico("chTrato").setOption(Object.assign(base(), {
      legend: { show: false },
      grid: { left: 20, right: 24, top: 24, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "axis", valueFormatter: (v) => fmt1.format(v) + "%" }),
      xAxis: ejeCat(anios), yAxis: ejeValor({ min: 0, axisLabel: { color: css("--ink-subtle"), formatter: "{value}%" } }),
      series: [{ name: "Trato directo", type: "line", data: valores, symbolSize: 9, lineStyle: { width: 2 },
        itemStyle: { color: css("--serie-1"), borderColor: css("--surface-1"), borderWidth: 2 },
        label: { show: true, position: "top", color: css("--ink-muted"), formatter: (p) => fmt1.format(p.value) + "%" } }],
    }), true);
  }

  // ---------- Qué se compra ----------
  function renderRubro(f) {
    const g = sumar(filas({ anio: f.anio, region: f.region }), (r) => r[2]);
    const orden = D.dim.rubro.map((n, i) => ({ n, i, o: g[i] || { monto: 0, montoPyme: 0, montoSin: 0 } }))
      .sort((a, b) => a.o.monto - b.o.monto);
    document.getElementById("subRubro").textContent = "US$ millones, " + estado.anio +
      (estado.region >= 0 ? ", " + D.dim.region[estado.region].nombre : "") + ". Clic en una barra para filtrar por ese rubro.";
    const sel = estado.rubro;
    const op = (i) => (sel < 0 || sel === i ? 1 : 0.3);
    const sup = css("--surface-1");
    const ch = grafico("chRubro");
    ch.setOption(Object.assign(base(), {
      grid: { left: 20, right: 24, top: 36, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: tipMonto }),
      xAxis: ejeValor(), yAxis: ejeCat(orden.map((d) => d.n)),
      series: [
        { name: "MiPyme", type: "bar", stack: "t", barMaxWidth: 26,
          data: orden.map((d) => ({ value: +d.o.montoPyme.toFixed(1), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-1"), borderColor: sup, borderWidth: 1 } },
        { name: "Grandes empresas", type: "bar", stack: "t",
          data: orden.map((d) => ({ value: +(d.o.monto - d.o.montoPyme - d.o.montoSin).toFixed(1), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-2"), borderColor: sup, borderWidth: 1 } },
      ].concat(IDX_SIN >= 0 ? [
        { name: "Sin clasificar", type: "bar", stack: "t",
          data: orden.map((d) => ({ value: +d.o.montoSin.toFixed(1), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-sin"), borderColor: sup, borderWidth: 1 } },
      ] : []),
    }), true);
    ch.off("click");
    ch.on("click", (p) => { const i = orden[p.dataIndex].i; estado.rubro = estado.rubro === i ? -1 : i; render(); });
  }

  // ---------- Dónde se compra ----------
  function renderRegion(f) {
    const g = sumar(filas({ anio: f.anio, rubro: f.rubro }), (r) => r[1]);
    const lista = D.dim.region.map((r, i) => ({ n: r.nombre, i, o: g[i] || { monto: 0, montoPyme: 0 } }));
    const tot = Object.values(g).reduce((s, o) => ({ m: s.m + o.monto, p: s.p + o.montoPyme }), { m: 0, p: 0 });
    const sel = estado.region;
    const op = (i) => (sel < 0 || sel === i ? 1 : 0.3);
    document.getElementById("subRegion").textContent = "US$ millones, " + estado.anio +
      (estado.rubro >= 0 ? ", " + D.dim.rubro[estado.rubro].toLowerCase() : "") + ". Clic en una barra para filtrar por esa región.";

    const porMonto = [...lista].sort((a, b) => a.o.monto - b.o.monto);
    const ch1 = grafico("chRegion");
    ch1.setOption(Object.assign(base(), {
      legend: { show: false }, grid: { left: 20, right: 56, top: 8, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "item", valueFormatter: tipMonto }),
      xAxis: ejeValor(), yAxis: ejeCat(porMonto.map((d) => d.n)),
      series: [{ name: "Monto", type: "bar", barMaxWidth: 20,
        data: porMonto.map((d) => ({ value: +d.o.monto.toFixed(1), itemStyle: { opacity: op(d.i) } })),
        itemStyle: { color: css("--serie-1"), borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => fmt0.format(p.value) } }],
    }), true);
    ch1.off("click");
    ch1.on("click", (p) => { const i = porMonto[p.dataIndex].i; estado.region = estado.region === i ? -1 : i; render(); });

    const porPyme = [...lista].map((d) => ({ ...d, p: pct(d.o.montoPyme, d.o.monto) })).sort((a, b) => a.p - b.p);
    const ch2 = grafico("chRegionPyme");
    ch2.setOption(Object.assign(base(), {
      legend: { show: false }, grid: { left: 20, right: 56, top: 28, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "item", valueFormatter: (v) => fmt1.format(v) + "%" }),
      xAxis: ejeValor({ min: 0, max: 100, axisLabel: { color: css("--ink-subtle"), formatter: "{value}%" } }),
      yAxis: ejeCat(porPyme.map((d) => d.n)),
      series: [{ name: "% mipyme", type: "bar", barMaxWidth: 20,
        data: porPyme.map((d) => ({ value: +d.p.toFixed(1), itemStyle: { opacity: op(d.i) } })),
        itemStyle: { color: css("--serie-1"), borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => fmt1.format(p.value) + "%" },
        markLine: { symbol: "none", silent: true, lineStyle: { color: css("--ink-subtle"), type: "dashed" },
          label: { formatter: "País " + fmt1.format(pct(tot.p, tot.m)) + "%", color: css("--ink-muted"), position: "end" },
          data: [{ xAxis: +pct(tot.p, tot.m).toFixed(1) }] } }],
    }), true);
    ch2.off("click");
    ch2.on("click", (p) => { if (p.componentType !== "series") return; const i = porPyme[p.dataIndex].i; estado.region = estado.region === i ? -1 : i; render(); });
  }

  // ---------- Tabla y CSV ----------
  function renderTabla(f) {
    const g = sumar(filas(f), (r) => r[2]);
    const filasT = Object.entries(g).map(([i, o]) => ({ n: D.dim.rubro[i], o })).sort((a, b) => b.o.monto - a.o.monto);
    const tot = sumar(filas(f))._;
    const fila = (n, o, b) => `<tr${b ? ' style="font-weight:700"' : ""}><td>${n}</td><td class="num">${fmt1.format(o.monto)}</td><td class="num">${fmt0.format(o.ordenes)}</td><td class="num">${fmt1.format(pct(o.montoPyme, o.monto))}%</td><td class="num">${fmt1.format(pct(o.montoTD, o.monto))}%</td></tr>`;
    document.querySelector("#tablaRubros tbody").innerHTML =
      filasT.map((d) => fila(d.n, d.o)).join("") + (tot ? fila("Total", tot, true) : "");
  }

  function descargarCsv() {
    const enc = ["anio", "region", "rubro", "modalidad", "tamano_proveedor", "monto_usd_millones", "ordenes"];
    const dec = (x) => String(x).replace(".", ",");
    const lineas = filas({ anio: estado.anio, region: estado.region, rubro: estado.rubro }).map((r) => [
      D.dim.anio[r[0]], D.dim.region[r[1]].nombre, D.dim.rubro[r[2]], D.dim.tipo[r[3]], D.dim.tamano[r[4]], dec(r[5]), r[6],
    ].map((v) => (/[;"\n]/.test(v) ? '"' + String(v).replace(/"/g, '""') + '"' : v)).join(";"));
    const aviso = D.meta.es_ejemplo ? ["# DATOS DE EJEMPLO, NO REALES"] : [];
    const blob = new Blob(["﻿" + aviso.concat([enc.join(";")], lineas).join("\r\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "compras_estado_" + estado.anio + (D.meta.es_ejemplo ? "_EJEMPLO" : "") + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function renderCuadre() {
    const fmtV = (v) => (v == null ? "Pendiente" : (Number.isInteger(v) ? fmt0.format(v) : fmt1.format(v)));
    document.querySelector("#tablaCuadre tbody").innerHTML = D.cuadre.map((c) => {
      let est = "Pendiente";
      if (c.calculado != null) {
        const dif = Math.abs(pct(c.calculado - c.oficial, c.oficial));
        est = dif <= 1 ? "Cuadra" : "Revisar (" + fmt1.format(dif) + "%)";
      }
      return `<tr><td>${c.anio}</td><td>${c.indicador}</td><td class="num">${fmtV(c.oficial)}</td><td class="num">${fmtV(c.calculado)}</td><td><span class="estado">${est}</span></td></tr>`;
    }).join("");
  }
})();
