/* ¿Cómo compra el Estado? · Lógica de la página
   Lee compras.json (capa oro, desde GitHub con respaldo local) y calcula todo en el navegador del visitante.
   No necesita servidor: funciona como archivo estático en Netlify. */
(function () {
  "use strict";

  const estado = { anio: null, region: -1, rubro: -1, metrica: "monto" };
  let D = null;          // datos cargados
  const graficos = {};   // instancias de ECharts

  // ---------- formato ----------
  const fmt0 = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
  const fmt1 = new Intl.NumberFormat("es-CL", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const pct = (a, b) => (b ? (a / b) * 100 : 0);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const fechaLarga = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("es-CL", { day: "numeric", month: "long", year: "numeric" });
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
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
    IDX_TD = D.dim.tipo.indexOf("Trato directo");
    IDX_SIN = D.dim.tamano.indexOf("Sin clasificar");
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
    renderHallazgos();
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
      D.dim.region.map((r, i) => ({ r, i })).filter(({ i }) => D.cubo.some((x) => x[1] === i && x[5] > 0))
        .map(({ r, i }) => `<option value="${i}">${esc(r.nombre)}</option>`).join("");
    fr.addEventListener("change", () => { estado.region = +fr.value; render(); });
    const fu = document.getElementById("fRubro");
    fu.innerHTML = '<option value="-1">Todos los rubros</option>' +
      D.dim.rubro.map((r, i) => ({ r, i })).sort((a, b) => a.r.localeCompare(b.r, "es"))
        .map(({ r, i }) => `<option value="${i}">${esc(rubroCorto(i))}</option>`).join("");
    fu.addEventListener("change", () => { estado.rubro = +fu.value; render(); });
    document.querySelectorAll("#fMetrica .chip").forEach((c) =>
      c.addEventListener("click", () => { estado.metrica = c.dataset.m; render(); }));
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
  function filas(f, fuente) {
    const ia = f.anio != null ? D.dim.anio.indexOf(f.anio) : -1;
    return (fuente || D.cubo).filter((r) =>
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
  let refPrevio = null;  // texto del período contra el que se compara
  let IDX_SIN = -1;   // "Sin clasificar": personas naturales y RUT que no están en la nómina del SII

  // ---------- render general ----------
  function render() {
    sincronizarFiltros();
    escribirUrl();
    const f = { anio: estado.anio, region: estado.region, rubro: estado.rubro };
    const actual = sumar(filas(f))._ || { monto: 0, ordenes: 0, montoPyme: 0, ordPyme: 0, montoTD: 0 };
    const ia = D.dim.anio.indexOf(estado.anio);
    let previo = null;
    refPrevio = null;
    if (estado.anio === D.meta.anio_en_curso) {
      // Año en curso: solo se compara contra el mismo período del año anterior (clave "comparable" del JSON)
      const c = D.comparable;
      if (c && c.cubo && c.anio === estado.anio - 1) {
        previo = sumar(filas({ ...f, anio: c.anio }, c.cubo))._ || null;
        refPrevio = "mismo período " + c.anio;
      }
    } else if (ia > 0) {
      previo = sumar(filas({ ...f, anio: D.dim.anio[ia - 1] }))._ || null;
      refPrevio = String(D.dim.anio[ia - 1]);
    }

    renderResumen(actual);
    renderKpis(actual, previo);
    renderMensual();
    renderTipo(f);
    renderTrato();
    renderRubro(f);
    renderRegion(f);
    renderProveedores(f);
    renderTabla(f);
    renderCuadre();
  }

  function contexto() {
    const partes = [];
    if (estado.region >= 0) partes.push("en la región " + (D.dim.region[estado.region].cod === "RM" ? "Metropolitana" : "de " + D.dim.region[estado.region].nombre));
    if (estado.rubro >= 0) partes.push("en " + rubroTexto(estado.rubro));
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
      return `<span class="${d >= 0 ? "sube" : "baja"}">${d >= 0 ? "+" : ""}${fmt1.format(d)} pp</span> vs ${refPrevio}`;
    }
    const d = pct(actual - previo, previo);
    return `<span class="${d >= 0 ? "sube" : "baja"}">${d >= 0 ? "+" : ""}${fmt1.format(d)}%</span> vs ${refPrevio}`;
  }

  function renderKpis(a, p) {
    const pmA = pct(a.montoPyme, a.monto), tdA = pct(a.montoTD, a.monto);
    const items = [
      { e: "Monto transado", v: a.monto > 0 && a.monto < 1 ? fmt0.format(a.monto * 1000) : a.monto < 10 ? fmt1.format(a.monto) : fmt0.format(a.monto), u: a.monto > 0 && a.monto < 1 ? "US$ mil" : "US$ M", var: variacion(a.monto, p && p.monto) },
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
    let nota;
    if (estado.anio !== D.meta.anio_en_curso) nota = refPrevio ? "Variación contra el año anterior completo. pp: puntos porcentuales." : "";
    else if (refPrevio) nota = `${estado.anio}* es el año en curso (1 de enero al ${corte(true).replace(/^el /, "")}). Se compara con el mismo período de ${D.comparable.anio}. pp: puntos porcentuales.`;
    else nota = `${estado.anio}* es el año en curso (enero a ${corte(false)}). La comparación con el mismo período del año anterior todavía no está disponible.`;
    document.getElementById("notaKpi").textContent = nota;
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
    type: "value", axisLabel: { color: css("--ink-subtle"), formatter: (v) => fmtM(v) },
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
  // Montos en US$ millones con unidad adaptable: bajo 1 millón se muestran en miles para que no queden en 0
  function fmtM(v) {
    const a = Math.abs(v);
    if (a === 0) return "0";
    if (a >= 10) return fmt0.format(v);
    if (a >= 1) return fmt1.format(v) + " M";
    return fmt0.format(v * 1000) + " mil";
  }
  const tipMonto = (v) => "US$ " + (Math.abs(v) >= 1 ? fmt1.format(v) + " M" : fmt0.format(v * 1000) + " mil");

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
      pyme.push(+mapa.get(k).p.toFixed(3)); grande.push(+mapa.get(k).g.toFixed(3)); sin.push(+mapa.get(k).s.toFixed(3));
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
      series: [{ name: "Monto", type: "bar", data: datos.map((d) => +d.v.toFixed(3)), barMaxWidth: 26,
        itemStyle: { color: css("--serie-1"), borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => fmtM(p.value) } }],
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
  const TOP_RUBROS = 12;
  const rubroTexto = (i) => ((D.dim.rubro_corto && D.dim.rubro_corto[i]) || D.dim.rubro[i]).toLowerCase();
  function rubroCorto(i) {
    const c = D.dim.rubro_corto && D.dim.rubro_corto[i];
    if (c) return c;
    const n = D.dim.rubro[i];
    return n.length > 38 ? n.slice(0, 36).replace(/[\s,]+\S*$/, "") + "…" : n;
  }
  function renderRubro(f) {
    const g = sumar(filas({ anio: f.anio, region: f.region }), (r) => r[2]);
    const todos = D.dim.rubro.map((n, i) => ({ n: rubroCorto(i), full: n, i, o: g[i] || { monto: 0, montoPyme: 0, montoSin: 0 } }))
      .filter((d) => d.o.monto > 0).sort((a, b) => b.o.monto - a.o.monto);
    // Se grafican los TOP_RUBROS más grandes; el resto se informa en el subtítulo y está completo en la tabla
    let orden = todos.slice(0, TOP_RUBROS);
    const resto = todos.slice(TOP_RUBROS);
    const montoResto = resto.reduce((s, d) => s + d.o.monto, 0);
    orden = orden.reverse();
    document.getElementById("subRubro").textContent = "US$ millones, " + estado.anio +
      (estado.region >= 0 ? ", " + D.dim.region[estado.region].nombre : "") + ". " +
      (resto.length ? `Los ${TOP_RUBROS} rubros más grandes de ${todos.length}; los otros ${resto.length} suman US$ ${fmt0.format(montoResto)} M y están en la pestaña Datos. ` : "") +
      "Clic en una barra para filtrar por ese rubro.";
    const sel = estado.rubro;
    const op = (i) => (sel < 0 || sel === i ? 1 : 0.3);
    const sup = css("--surface-1");
    const ch = grafico("chRubro");
    const fullDe = (n) => (orden.find((d) => d.n === n) || {}).full || n;
    ch.setOption(Object.assign(base(), {
      grid: { left: 20, right: 24, top: 36, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "axis", axisPointer: { type: "shadow" },
        formatter: (ps) => esc(fullDe(ps[0].name)) + ps.map((p) => "<br>" + p.marker + p.seriesName + ": <b>" + tipMonto(p.value) + "</b>").join("") }),
      xAxis: ejeValor(), yAxis: ejeCat(orden.map((d) => d.n)),
      series: [
        { name: "MiPyme", type: "bar", stack: "t", barMaxWidth: 26,
          data: orden.map((d) => ({ value: +d.o.montoPyme.toFixed(3), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-1"), borderColor: sup, borderWidth: 1 } },
        { name: "Grandes empresas", type: "bar", stack: "t",
          data: orden.map((d) => ({ value: +(d.o.monto - d.o.montoPyme - d.o.montoSin).toFixed(3), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-2"), borderColor: sup, borderWidth: 1 } },
      ].concat(IDX_SIN >= 0 ? [
        { name: "Sin clasificar", type: "bar", stack: "t",
          data: orden.map((d) => ({ value: +d.o.montoSin.toFixed(3), itemStyle: { opacity: op(d.i) } })),
          itemStyle: { color: css("--serie-sin"), borderColor: sup, borderWidth: 1 } },
      ] : []),
    }), true);
    ch.off("click");
    ch.on("click", (p) => { const i = orden[p.dataIndex].i; if (i < 0) return; estado.rubro = estado.rubro === i ? -1 : i; render(); });
  }

  // ---------- Dónde se compra: mapa + barras ----------
  const METRICAS = {
    monto: { t: "Monto", sub: "US$ millones", v: (o) => o.monto, f: (v) => fmtM(v), tip: tipMonto },
    pyme: { t: "% mipyme", sub: "% del monto de cada región que va a mipymes", v: (o) => pct(o.montoPyme, o.monto), f: (v) => fmt1.format(v) + "%", tip: (v) => fmt1.format(v) + "%" },
    td: { t: "% trato directo", sub: "% del monto de cada región comprado por trato directo", v: (o) => pct(o.montoTD, o.monto), f: (v) => fmt1.format(v) + "%", tip: (v) => fmt1.format(v) + "%" },
  };
  let mapaListo = false;
  function cargarMapa() {
    if (mapaListo || cargarMapa.pendiente) return;
    cargarMapa.pendiente = true;
    fetch("geo/regiones-chile.json").then((r) => r.json()).then((geo) => {
      echarts.registerMap("chile", geo);
      mapaListo = true; render();
    }).catch(() => { document.getElementById("chMapa").textContent = "No se pudo cargar el mapa."; });
  }

  function renderRegion(f) {
    const met = METRICAS[estado.metrica] || METRICAS.monto;
    document.querySelectorAll("#fMetrica .chip").forEach((c) => c.setAttribute("aria-checked", String(c.dataset.m === estado.metrica)));
    const g = sumar(filas({ anio: f.anio, rubro: f.rubro }), (r) => r[1]);
    // Solo regiones con compras en este corte ("Sin región" en 0 no se muestra)
    const lista = D.dim.region.map((r, i) => ({ n: r.nombre, cod: r.cod, i, o: g[i] }))
      .filter((d) => d.o && d.o.monto > 0).map((d) => ({ ...d, v: met.v(d.o) }));
    const tot = Object.values(g).reduce((s, o) => ({ monto: s.monto + o.monto, montoPyme: s.montoPyme + o.montoPyme, montoTD: s.montoTD + o.montoTD }), { monto: 0, montoPyme: 0, montoTD: 0 });
    const sel = estado.region;
    const op = (i) => (sel < 0 || sel === i ? 1 : 0.3);
    const titulo = met.t + ", " + estado.anio + (estado.rubro >= 0 ? ", " + rubroCorto(estado.rubro).toLowerCase() : "");
    document.getElementById("subRegion").textContent = met.sub + ". " + titulo + ". Clic en una región para filtrar por ella.";

    // Mapa (las regiones sin geometría, como "Sin región", quedan solo en las barras)
    if (mapaListo) {
      // Cinco tramos con la misma cantidad de regiones cada uno (la Metropolitana no aplasta la escala)
      const vals = lista.filter((d) => d.cod !== "ND").map((d) => d.v).sort((x, y) => x - y);
      const oscuro = document.documentElement.dataset.theme !== "light";
      const colores = oscuro ? ["#5A4018", "#7A5518", "#A06B12", "#C8830D", "#F59E0B"] : ["#FBE3C2", "#F2BD7A", "#E0913A", "#C46A12", "#8A3B07"];
      const cortes = [0.2, 0.4, 0.6, 0.8].map((q) => vals[Math.min(vals.length - 1, Math.floor(q * vals.length))]);
      const lims = [vals[0]].concat(cortes, [vals[vals.length - 1]]);
      const piezas = [];
      for (let k = 0; k < 5; k++) {
        if (k > 0 && lims[k] === lims[k - 1]) continue;
        piezas.push({ gte: lims[k], lt: k === 4 ? lims[5] + 1e-9 : lims[k + 1], color: colores[k], label: met.f(lims[k]) + " a " + met.f(lims[k + 1]) });
      }
      const chM = grafico("chMapa");
      chM.setOption({
        textStyle: { fontFamily: "Inter, system-ui, sans-serif" },
        tooltip: Object.assign(base().tooltip, { trigger: "item",
          formatter: (p) => { const d = lista.find((x) => x.cod === p.name); return d ? esc(d.n) + "<br><b>" + met.tip(d.v) + "</b>" : esc(p.name); } }),
        visualMap: { type: "piecewise", pieces: piezas.reverse(), orient: "vertical", left: 0, bottom: 10, itemWidth: 14, itemHeight: 10, itemGap: 6,
          textStyle: { color: css("--ink-muted"), fontSize: 11 } },
        series: [{ type: "map", map: "chile", roam: false, top: 10, bottom: 10, left: "48%", aspectScale: 0.85, selectedMode: false,
          itemStyle: { borderColor: css("--surface-1"), borderWidth: 0.8, areaColor: css("--surface-2") },
          emphasis: { label: { show: false }, itemStyle: { areaColor: css("--serie-2") } },
          data: lista.filter((d) => d.cod !== "ND").map((d) => ({ name: d.cod, value: +d.v.toFixed(3), itemStyle: { opacity: op(d.i) } })) }],
      }, true);
      chM.off("click");
      chM.on("click", (p) => { const d = lista.find((x) => x.cod === p.name); if (!d) return; estado.region = estado.region === d.i ? -1 : d.i; render(); });
    } else cargarMapa();

    // Barras ordenadas por la métrica elegida
    const orden = [...lista].sort((a, b) => a.v - b.v);
    const promedio = met.v(tot);
    const ch = grafico("chRegion");
    ch.setOption(Object.assign(base(), {
      legend: { show: false }, grid: { left: 20, right: 60, top: 28, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "item", valueFormatter: met.tip }),
      xAxis: met === METRICAS.monto ? ejeValor() : ejeValor({ min: 0, axisLabel: { color: css("--ink-subtle"), formatter: "{value}%" } }),
      yAxis: ejeCat(orden.map((d) => d.n)),
      series: [{ name: met.t, type: "bar", barMaxWidth: 18,
        data: orden.map((d) => ({ value: +d.v.toFixed(3), itemStyle: { opacity: op(d.i) } })),
        itemStyle: { color: css("--serie-1"), borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => met.f(p.value) },
        markLine: met === METRICAS.monto ? undefined : { symbol: "none", silent: true, lineStyle: { color: css("--ink-subtle"), type: "dashed" },
          label: { formatter: "País " + met.f(promedio), color: css("--ink-muted"), position: "end" },
          data: [{ xAxis: +promedio.toFixed(1) }] } }],
    }), true);
    ch.off("click");
    ch.on("click", (p) => { if (p.componentType !== "series") return; const i = orden[p.dataIndex].i; estado.region = estado.region === i ? -1 : i; render(); });
  }

  // ---------- Hallazgos: se calculan con el último año completo ----------
  function renderHallazgos() {
    const cont = document.getElementById("hallazgosLista");
    const completos = D.dim.anio.filter((a) => a !== D.meta.anio_en_curso);
    if (!completos.length) return;
    const anio = completos[completos.length - 1];
    const ia = D.dim.anio.indexOf(anio);
    const rows = D.cubo.filter((r) => r[0] === ia);
    const t = sumar(rows)._;
    if (!t) return;
    const r0 = (v) => Math.round(v);
    const items = [];

    // 1. Pymes: órdenes vs monto
    const ordG = rows.filter((r) => D.dim.tamano[r[4]] === "Grande").reduce((s, r) => s + r[6], 0);
    const montoG = rows.filter((r) => D.dim.tamano[r[4]] === "Grande").reduce((s, r) => s + r[5], 0);
    const tkP = (t.montoPyme / t.ordPyme) * 1000, tkG = (montoG / ordG) * 1000; // US$ miles por orden
    items.push({
      h: `Las pymes reciben ${r0(pct(t.ordPyme, t.ordenes))} de cada 100 órdenes, pero solo ${r0(pct(t.montoPyme, t.monto))} de cada 100 dólares`,
      p: `En ${anio}, la orden promedio de una mipyme fue de US$ ${fmt1.format(tkP)} mil, contra US$ ${fmt1.format(tkG)} mil de una gran empresa. Un ${fmt1.format(pct(t.montoSin, t.monto))}% del monto fue a proveedores sin clasificar (sobre todo personas naturales), así que la participación pyme real puede ser algo mayor.`,
      q: "¿Tu ticket promedio te deja fuera de las compras grandes?",
    });

    // 2. Compra Ágil
    const iCA = D.dim.tipo.indexOf("Compra ágil");
    if (iCA >= 0) {
      const ca = sumar(rows.filter((r) => r[3] === iCA))._;
      if (ca) items.push({
        h: `Compra Ágil: ${r0(pct(ca.ordenes, t.ordenes))} de cada 100 órdenes y apenas ${fmt1.format(pct(ca.monto, t.monto))}% del monto`,
        p: `Es la modalidad para compras pequeñas y rápidas. Ahí las mipymes se llevan el ${fmt1.format(pct(ca.montoPyme, ca.monto))}% del monto, frente al ${fmt1.format(pct(t.montoPyme, t.monto))}% del total de compras del Estado.`,
        q: "¿Tienes tu catálogo listo para cotizar en 24 horas?",
      });
    }

    // 3. Trato directo por rubro (rubros con nombre y al menos 2% del monto)
    const gr = sumar(rows, (r) => r[2]);
    const rub = Object.entries(gr).map(([i, o]) => ({ i: +i, o, td: pct(o.montoTD, o.monto) }))
      .filter((d) => !/^otros/i.test(D.dim.rubro[d.i]) && d.o.monto >= t.monto * 0.02).sort((a, b) => b.td - a.td);
    if (rub.length >= 2) items.push({
      h: `El trato directo se lleva ${fmt1.format(pct(t.montoTD, t.monto))}% del monto, y en ${rubroTexto(rub[0].i)} llega a ${fmt1.format(rub[0].td)}%`,
      p: `El trato directo es la compra sin competencia abierta, permitida en casos como proveedor único o emergencia. Después de ${rubroTexto(rub[0].i)}, el rubro donde más pesa es ${rubroTexto(rub[1].i)} (${fmt1.format(rub[1].td)}%).`,
      q: "Si vendes en esos rubros: ¿cuánto de tu venta al Estado depende de no tener competencia?",
    });

    // 4. Regiones vs Metropolitana
    const iRM = D.dim.region.findIndex((r) => r.cod === "RM");
    if (iRM >= 0) {
      const gReg = sumar(rows, (r) => (r[1] === iRM ? "rm" : D.dim.region[r[1]].cod === "ND" ? "nd" : "reg"));
      const rm = gReg.rm, reg = gReg.reg;
      const porReg = sumar(rows, (r) => r[1]);
      const top = Object.entries(porReg).map(([i, o]) => ({ i: +i, o, p: pct(o.montoPyme, o.monto) }))
        .filter((d) => d.i !== iRM && D.dim.region[d.i].cod !== "ND" && d.o.monto >= t.monto * 0.005).sort((a, b) => b.p - a.p)[0];
      if (rm && reg) items.push({
        h: `En regiones, las pymes se llevan ${r0(pct(reg.montoPyme, reg.monto))} de cada 100 dólares; en la Metropolitana, ${r0(pct(rm.montoPyme, rm.monto))}`,
        p: `La Región Metropolitana, donde se concentran ministerios y servicios centrales, explica el ${fmt1.format(pct(rm.monto, t.monto))}% de todo lo que compra el Estado, y le compra sobre todo a grandes empresas.` +
          (top ? ` La región donde las pymes pesan más es ${D.dim.region[top.i].nombre} (${fmt1.format(top.p)}%).` : ""),
        q: "¿Dónde está la demanda que hoy no estás atendiendo?",
      });
    }

    cont.innerHTML = items.map((d) => `<li><h3>${esc(d.h)}</h3><p>${esc(d.p)}</p><p class="pregunta">${esc(d.q)}</p></li>`).join("");
    document.getElementById("notaHallazgos").textContent =
      `Cifras de ${anio}, el último año completo. Se recalculan solas con cada actualización de los datos.`;
  }

  // ---------- A quién se compra: top 10 proveedores ----------
  // proveedores_top trae el top por año en tres cortes: país, cada región y cada rubro (no región + rubro a la vez)
  function renderProveedores(f) {
    const P = D.proveedores_top, sub = document.getElementById("subProv"), conc = document.getElementById("concProv");
    const el = document.getElementById("chProv");
    if (!P || !P.filas || !P.filas.length) {
      conc.textContent = "";
      sub.textContent = "Este gráfico aparecerá cuando la actualización de datos incluya los proveedores.";
      if (graficos.chProv) { graficos.chProv.dispose(); delete graficos.chProv; }
      el.style.display = "none";
      return;
    }
    el.style.display = "";
    const ia = D.dim.anio.indexOf(f.anio);
    let reg = f.region, rub = f.rubro, aviso = "";
    if (reg >= 0 && rub >= 0) { rub = -1; aviso = " Con región y rubro a la vez se muestra el top de la región, para todos los rubros."; }
    const top = P.filas.filter((r) => r[0] === ia && r[1] === reg && r[2] === rub).sort((a, b) => b[4] - a[4]).slice(0, 10);
    const total = (sumar(filas({ anio: f.anio, region: reg, rubro: rub }))._ || { monto: 0 }).monto;
    const sumaTop = top.reduce((s, r) => s + r[4], 0);
    const donde = (reg >= 0 ? " en " + D.dim.region[reg].nombre : "") + (rub >= 0 ? " en " + rubroTexto(rub) : "");
    sub.textContent = "US$ millones, " + estado.anio + donde + ". Color según tamaño del proveedor." + aviso;
    conc.innerHTML = top.length && total
      ? `Los ${top.length} proveedores más grandes${esc(donde)} se llevan <strong>${fmt1.format(pct(sumaTop, total))}%</strong> del monto ${esc(etiquetaAnio())}.`
      : "";
    const colorTam = [css("--serie-1"), css("--serie-2"), css("--serie-sin") || css("--ink-subtle")];
    const nombre = (r) => P.dim[r[3]].nombre;
    const datos = [...top].reverse();
    const corto = (n) => (n.length > 40 ? n.slice(0, 38).replace(/[\s,.]+\S*$/, "") + "…" : n);
    grafico("chProv").setOption(Object.assign(base(), {
      grid: { left: 20, right: 70, top: 36, bottom: 8, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: "item",
        formatter: (p) => { const r = datos[p.dataIndex], fa = P.dim[r[3]].fantasia;
          return "<b>" + esc(nombre(r)) + "</b>" + (fa ? "<br>También conocido como: " + esc(fa) : "") + "<br>" + esc(D.dim.tamano[P.dim[r[3]].tamano] || "") +
          "<br>Monto: <b>" + tipMonto(r[4]) + "</b><br>Órdenes: " + fmt0.format(r[5]); } }),
      xAxis: ejeValor(),
      // Razón social arriba y, si difiere, el nombre de fantasía en gris debajo
      yAxis: ejeCat(datos.map((r, k) => String(k)), { axisLabel: { color: css("--ink-muted"), lineHeight: 15,
        formatter: (v) => { const r = datos[+v], fa = P.dim[r[3]].fantasia;
          return "{n|" + corto(nombre(r)) + "}" + (fa ? "\n{f|" + corto(fa) + "}" : ""); },
        rich: { n: { color: css("--ink-muted"), fontSize: 12 }, f: { color: css("--ink-subtle"), fontSize: 11, fontStyle: "italic" } } } }),
      // Una serie por tamaño, apiladas: cada barra solo tiene valor en la serie de su tamaño
      series: D.dim.tamano.map((t, k) => ({ name: t, type: "bar", stack: "p", barMaxWidth: 22,
        data: datos.map((r) => ((P.dim[r[3]].tamano === k) ? +r[4].toFixed(3) : "-")),
        itemStyle: { color: colorTam[k], borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: css("--ink-muted"), formatter: (p) => fmtM(p.value) } })),
    }), true);
  }

  // ---------- Tabla y CSV ----------
  function renderTabla(f) {
    const g = sumar(filas(f), (r) => r[2]);
    const filasT = Object.entries(g).map(([i, o]) => ({ n: D.dim.rubro[i], o })).sort((a, b) => b.o.monto - a.o.monto);
    const tot = sumar(filas(f))._;
    const fila = (n, o, b) => `<tr${b ? ' style="font-weight:700"' : ""}><td>${n}</td><td class="num">${o.monto > 0 && o.monto < 1 ? new Intl.NumberFormat("es-CL", { minimumFractionDigits: 2, maximumFractionDigits: 3 }).format(o.monto) : fmt1.format(o.monto)}</td><td class="num">${fmt0.format(o.ordenes)}</td><td class="num">${fmt1.format(pct(o.montoPyme, o.monto))}%</td><td class="num">${fmt1.format(pct(o.montoTD, o.monto))}%</td></tr>`;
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
    const NOMBRE = { cuadra: "Cuadra", explicada: "Diferencia explicada", revisar: "En revisión" };
    document.querySelector("#tablaCuadre tbody").innerHTML = D.cuadre.map((c) => {
      let est = "Pendiente", cls = "";
      if (c.calculado != null) {
        const dif = Math.abs(pct(c.calculado - c.oficial, c.oficial));
        const clave = c.estado || (dif <= 1 ? "cuadra" : c.nota ? "explicada" : "revisar");
        est = NOMBRE[clave] || clave;
        if (clave !== "cuadra") est += " (" + fmt1.format(dif) + "%)";
        cls = " estado-" + clave;
      }
      const nota = c.nota ? `<div class="cuadre-nota">${esc(c.nota)}</div>` : "";
      return `<tr><td>${c.anio}</td><td>${esc(c.indicador)}${nota}</td><td class="num">${fmtV(c.oficial)}</td><td class="num">${fmtV(c.calculado)}</td><td><span class="estado${cls}">${est}</span></td></tr>`;
    }).join("");
  }
})();
