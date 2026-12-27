import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle, ArrowDownToLine, ArrowDownRight, ArrowUpRight, Beef,
  CalendarDays, Check, ChevronDown, ClipboardList, Egg,
  LayoutDashboard, Leaf, Menu, Plus, Search, Sparkles, Wheat, X,
} from "lucide-react";
import AiAssistant from "./AiAssistant.jsx";

const today = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const animalCategories = [
  "Servicio-Gestación", "Maternidad y Lactancia", "Iniciación", "Desarrollo",
  "Terminación", "Otros animales",
];
const foodCategories = [...animalCategories, "Uso general", "Forraje", "Amamantando"];
const eventTypes = [
  "Faena", "Muerto", "Baja", "Abigeato", "Venta", "Tratamiento",
  "Vacunación", "Inseminación", "Parto", "Destete", "Cambio de categoría",
];

async function request(path, options = {}) {
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const headers = { ...(!isFormData && options.body ? { "Content-Type": "application/json" } : {}), ...options.headers };
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Error ${response.status}`);
  }
  if (response.status === 204) return null;
  return response.json();
}

const number = (value, digits = 1) =>
  new Intl.NumberFormat("es-AR", { maximumFractionDigits: digits }).format(value ?? 0);

function App() {
  const [page, setPage] = useState("dashboard");
  const [dashboard, setDashboard] = useState(null);
  const [animals, setAnimals] = useState([]);
  const [foods, setFoods] = useState([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [dialog, setDialog] = useState(null);
  const [filter, setFilter] = useState("Todas las categorías");
  const [search, setSearch] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);

  const refresh = useCallback(async () => {
    setError("");
    try {
      const [nextDashboard, nextAnimals, nextFoods] = await Promise.all([
        request("/api/dashboard"), request("/api/animals"), request("/api/foods"),
      ]);
      setDashboard(nextDashboard);
      setAnimals(nextAnimals);
      setFoods(nextFoods);
    } catch (reason) {
      setError(reason.message || "No se pudo conectar con el servidor.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const flash = (message) => {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 3200);
  };

  async function saveAnimal(values) {
    await request("/api/animals", { method: "POST", body: JSON.stringify(values) });
    await refresh();
    setDialog(null);
    flash("Animal registrado correctamente.");
  }

  async function saveWeight(animal, values) {
    await request(`/api/animals/${animal.id}/weights`, { method: "POST", body: JSON.stringify(values) });
    await refresh();
    setDialog(null);
    flash("Pesaje guardado.");
  }

  async function saveEvent(animal, values) {
    await request(`/api/animals/${animal.id}/events`, { method: "POST", body: JSON.stringify(values) });
    await refresh();
    setDialog(null);
    flash("Evento registrado en la ficha del animal.");
  }

  async function saveFood(values, existing) {
    const path = existing ? `/api/foods/${existing.id}` : "/api/foods";
    await request(path, {
      method: existing ? "PATCH" : "POST",
      body: JSON.stringify(values),
    });
    await refresh();
    setDialog(null);
    flash(existing ? "Stock actualizado." : "Alimento agregado al inventario.");
  }

  async function exportWorkbook() {
    try {
      const response = await fetch("/api/export.xlsx");
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || "No se pudo exportar la planilla.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `Granja_Moviendo_Montañas_${today()}.xlsx`;
      link.click();
      URL.revokeObjectURL(url);
      flash("Planilla Excel exportada con los datos actuales.");
    } catch (reason) {
      setError(reason.message || "No se pudo exportar la planilla.");
    }
  }

  const visibleAnimals = useMemo(() => animals.filter((animal) => {
    const matchesCategory = filter === "Todas las categorías" || animal.category === filter;
    const matchesSearch = `${animal.identifier} ${animal.category} ${animal.notes}`
      .toLocaleLowerCase("es").includes(search.toLocaleLowerCase("es"));
    return matchesCategory && matchesSearch;
  }), [animals, filter, search]);

  const navigate = (nextPage) => {
    setPage(nextPage);
    setMobileMenu(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Leaf size={21} strokeWidth={2.2} /></div>
          <div><strong>Moviendo Montañas</strong><span>GESTIÓN RURAL</span></div>
          <button className="icon-button mobile-close" onClick={() => setMobileMenu(false)} aria-label="Cerrar menú"><X size={18} /></button>
        </div>
        <div className="farm-tag"><span className="online-dot" /> DESPEÑADEROS · CÓRDOBA</div>
        <div className="nav-caption">GESTIÓN</div>
        <nav className="nav-list" aria-label="Navegación principal">
          <NavItem active={page === "dashboard"} icon={<LayoutDashboard size={18} />} onClick={() => navigate("dashboard")}>Tablero</NavItem>
          <NavItem active={page === "animals"} icon={<Beef size={18} />} onClick={() => navigate("animals")}>Animales <span className="nav-count">{dashboard?.active_animals ?? "—"}</span></NavItem>
          <NavItem active={page === "foods"} icon={<Wheat size={18} />} onClick={() => navigate("foods")}>Alimentos</NavItem>
          <NavItem active={page === "ai"} icon={<Sparkles size={18} />} onClick={() => navigate("ai")}>Asistente IA</NavItem>
        </nav>
        <div className="sidebar-bottom">
          <div className="season-card"><div className="season-icon"><CalendarDays size={17} /></div><div><b>Registro activo</b><span>Temporada 2026</span></div></div>
          <div className="user-card"><div className="avatar">MM</div><div><b>Granja Moviendo Montañas</b><span>Administrador</span></div><ChevronDown size={16} className="user-chevron" /></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button mobile-menu" onClick={() => setMobileMenu(true)} aria-label="Abrir menú"><Menu size={20} /></button>
          <div className="breadcrumbs">Granja Moviendo Montañas <span>/</span> <b>{pageTitle(page)}</b></div>
          <div className="topbar-actions"><span className="today-label"><CalendarDays size={15} /> {new Date().toLocaleDateString("es-AR", { day: "numeric", month: "short", year: "numeric" })}</span><button className="button button-dark button-export" onClick={exportWorkbook}><ArrowDownToLine size={16} /> Exportar Excel</button></div>
        </header>

        <div className="content">
          {error && <div className="error-banner"><AlertCircle size={18} /><span>{error}</span><button className="icon-button" onClick={() => setError("")} aria-label="Cerrar error"><X size={16} /></button></div>}
          {busy ? <div className="loading"><span className="spinner" /> Cargando datos de la granja…</div> : (
            <>
              {page === "dashboard" && <Dashboard dashboard={dashboard} foods={foods} onGoFoods={() => navigate("foods")} onGoAnimals={() => navigate("animals")} />}
              {page === "animals" && <AnimalsPage
                animals={visibleAnimals} filter={filter} search={search}
                onFilter={setFilter} onSearch={setSearch}
                onNew={() => setDialog({ kind: "animal" })}
                onWeight={(animal) => setDialog({ kind: "weight", animal })}
                onEvent={(animal) => setDialog({ kind: "event", animal })}
              />}
              {page === "foods" && <FoodsPage
                foods={foods}
                onNew={() => setDialog({ kind: "food" })}
                onEdit={(food) => setDialog({ kind: "food", food })}
              />}
              {page === "ai" && <AiAssistant request={request} />}
            </>
          )}
        </div>
      </main>
      {mobileMenu && <button className="mobile-backdrop" onClick={() => setMobileMenu(false)} aria-label="Cerrar menú" />}
      {notice && <div className="toast"><Check size={17} />{notice}</div>}
      {dialog && <Modal onClose={() => setDialog(null)}>
        {dialog.kind === "animal" && <AnimalForm onSave={saveAnimal} onCancel={() => setDialog(null)} />}
        {dialog.kind === "weight" && <WeightForm animal={dialog.animal} onSave={(values) => saveWeight(dialog.animal, values)} onCancel={() => setDialog(null)} />}
        {dialog.kind === "event" && <EventForm animal={dialog.animal} onSave={(values) => saveEvent(dialog.animal, values)} onCancel={() => setDialog(null)} />}
        {dialog.kind === "food" && <FoodForm food={dialog.food} onSave={(values) => saveFood(values, dialog.food)} onCancel={() => setDialog(null)} />}
      </Modal>}
    </div>
  );
}

function pageTitle(page) {
  if (page === "animals") return "Animales";
  if (page === "foods") return "Alimentos";
  if (page === "ai") return "Asistente IA";
  return "Tablero";
}

function NavItem({ active, icon, onClick, children }) {
  return <button className={`nav-item ${active ? "nav-item-active" : ""}`} onClick={onClick}>{icon}<span>{children}</span></button>;
}

function Dashboard({ dashboard, foods, onGoFoods, onGoAnimals }) {
  const rows = dashboard?.categories || [];
  const alerts = dashboard?.food_alerts || [];
  const maxCount = Math.max(...rows.map((row) => row.active_animals), 1);
  return (
    <>
      <div className="page-heading">
        <div><div className="eyebrow"><span className="eyebrow-line" /> RESUMEN DEL ESTABLECIMIENTO</div><h1>Tablero de control</h1><p>Una mirada clara al estado productivo de tu granja.</p></div>
        <div className="heading-date"><span>ACTUALIZADO</span><b>{new Date().toLocaleDateString("es-AR", { day: "2-digit", month: "long", year: "numeric" })}</b></div>
      </div>
      <section className="metric-grid">
        <MetricCard title="Animales activos" value={number(dashboard?.active_animals, 0)} unit="cabezas" icon={<Beef size={18} />} tone="green" delta="En todas las categorías" />
        <MetricCard title="Peso promedio" value={number(dashboard?.average_weight, 1)} unit="kg" icon={<ArrowUpRight size={18} />} tone="blue" delta="Último pesaje registrado" />
        <MetricCard title="GDP promedio" value={number(dashboard?.average_daily_gain, 3)} unit="kg / día" icon={<ArrowUpRight size={18} />} tone="amber" delta="Ganancia diaria de peso" />
        <MetricCard title="Autonomía mínima" value={number(dashboard?.minimum_food_autonomy_days, 1)} unit="días" icon={<Wheat size={18} />} tone={dashboard?.minimum_food_autonomy_days < 3 ? "red" : "green"} delta="Alimento con menor stock" />
      </section>
      <section className="dashboard-grid">
        <div className="panel category-panel">
          <div className="panel-heading"><div><h2>Resumen por categoría</h2><p>Existencias y evolución del rodeo</p></div><button className="text-button" onClick={onGoAnimals}>Ver animales <ArrowUpRight size={15} /></button></div>
          <div className="category-table-wrap"><table className="category-table"><thead><tr><th>CATEGORÍA</th><th>ACTIVOS</th><th>PESO PROM.</th><th>GDP</th><th>PROGRESO</th></tr></thead><tbody>
            {rows.map((row) => <tr key={row.category}><td><span className="category-dot" />{row.category}</td><td className="table-strong">{row.active_animals}</td><td>{number(row.average_weight, 1)} <small>kg</small></td><td>{number(row.average_daily_gain, 3)} <small>kg/d</small></td><td><div className="progress-cell"><div className="progress-track"><span style={{ width: `${Math.max(4, row.active_animals / maxCount * 100)}%` }} /></div><small>{Math.round(row.active_animals / maxCount * 100)}%</small></div></td></tr>)}
          </tbody></table></div>
          <div className="table-footnote"><span><span className="mini-dot" /> Animales activos</span><span>GDP = ganancia diaria de peso</span></div>
        </div>
        <div className="panel feed-panel">
          <div className="panel-heading"><div><h2>Estado de alimentos</h2><p>Inventario y alertas de stock</p></div><button className="icon-button" onClick={onGoFoods} aria-label="Ver inventario"><ArrowUpRight size={17} /></button></div>
          {alerts.length === 0 ? <div className="empty-alert"><div className="success-icon"><Check size={18} /></div><b>Todo en orden</b><span>No hay alimentos con stock crítico.</span></div> : <div className="alert-list">{alerts.slice(0, 4).map((food) => <div className="alert-row" key={food.id}><div className={`feed-symbol ${food.stock_status === "COMPRAR URGENTE" ? "feed-symbol-red" : ""}`}><Wheat size={16} /></div><div className="alert-info"><b>{food.name}</b><span>{number(food.total_stock_kg, 0)} kg · {number(food.autonomy_days, 1)} días</span></div><span className={`status-pill ${food.stock_status === "COMPRAR URGENTE" ? "status-red" : "status-amber"}`}>{food.stock_status === "COMPRAR URGENTE" ? "URGENTE" : "STOCK BAJO"}</span></div>)}</div>}
          <button className="feed-link" onClick={onGoFoods}>Ver inventario completo <ArrowUpRight size={15} /></button>
          <div className="feed-total"><div><span>Inventario total</span><b>{number(foods.reduce((sum, food) => sum + food.total_stock_kg, 0), 0)} <small>kg</small></b></div><div className="feed-total-icon"><Wheat size={18} /></div></div>
        </div>
      </section>
      <div className="method-note"><div className="note-icon"><ClipboardList size={17} /></div><p><b>Criterios del tablero</b><span>El peso actual toma el último pesaje registrado por animal. La GDP compara el primer y último pesaje; en lactancia se usa 1,40 kg como referencia al nacimiento. La autonomía se estima con el stock y el consumo diario configurado.</span></p></div>
    </>
  );
}

function MetricCard({ title, value, unit, icon, tone, delta }) {
  return <article className="metric-card"><div className="metric-top"><span>{title}</span><span className={`metric-icon metric-${tone}`}>{icon}</span></div><div className="metric-value">{value}<small>{unit}</small></div><div className="metric-foot"><span className="metric-dot" />{delta}</div></article>;
}

function AnimalsPage({ animals, filter, search, onFilter, onSearch, onNew, onWeight, onEvent }) {
  const active = animals.filter((animal) => animal.status === "Activo").length;
  return <>
    <div className="page-heading page-heading-row"><div><div className="eyebrow"><span className="eyebrow-line" /> REGISTRO INDIVIDUAL</div><h1>Animales</h1><p>Identificación, pesajes y trazabilidad de eventos.</p></div><button className="button button-green" onClick={onNew}><Plus size={17} /> Registrar animal</button></div>
    <div className="summary-strip"><div><span className="summary-icon"><Beef size={17} /></span><b>{animals.length}</b><span>registros</span></div><i /><div><span className="summary-dot" /><b>{active}</b><span>activos en esta vista</span></div><div className="summary-right"><Egg size={16} /> La lista se actualiza al guardar cambios</div></div>
    <section className="panel list-panel">
      <div className="list-toolbar"><div className="search-box"><Search size={17} /><input value={search} onChange={(event) => onSearch(event.target.value)} placeholder="Buscar por identificación…" /></div>      <div className="filter-select"><select value={filter} onChange={(event) => onFilter(event.target.value)}><option>Todas las categorías</option>{animalCategories.map((category) => <option key={category}>{category}</option>)}</select><ChevronDown size={15} /></div></div>
      <div className="table-scroll"><table className="data-table"><thead><tr><th>IDENTIFICACIÓN</th><th>CATEGORÍA</th><th>ÚLTIMO PESO</th><th>GDP</th><th>ÚLTIMO PESAJE</th><th>ESTADO</th><th className="actions-heading">ACCIONES</th></tr></thead><tbody>
        {animals.map((animal) => <tr key={animal.id}><td><b className="animal-id">{animal.identifier}</b>{animal.birth_date && <small className="sub-cell">Nac. {formatDate(animal.birth_date)}</small>}</td><td><span className="category-label"><span className="category-dot" />{animal.category}</span></td><td className="weight-cell">{animal.latest_weight == null ? "—" : `${number(animal.latest_weight, 2)} kg`}</td><td>{animal.average_daily_gain == null ? "—" : `${number(animal.average_daily_gain, 3)} kg/d`}</td><td>{animal.latest_weight_date ? formatDate(animal.latest_weight_date) : "—"}</td><td><span className={`animal-status ${animal.status === "Activo" ? "animal-status-active" : "animal-status-inactive"}`}><i />{animal.status}</span></td><td><div className="row-actions"><button title="Registrar pesaje" onClick={() => onWeight(animal)}><ArrowUpRight size={16} /></button><button title="Registrar evento" onClick={() => onEvent(animal)}><ClipboardList size={16} /></button></div></td></tr>)}
        {animals.length === 0 && <tr><td colSpan="7"><div className="empty-table">No hay animales para mostrar con estos filtros.</div></td></tr>}
      </tbody></table></div>
      <div className="table-bottom"><span>Mostrando <b>{animals.length}</b> animales</span><span><span className="mini-dot" /> Activo &nbsp; <span className="inactive-dot" /> Inactivo</span></div>
    </section>
  </>;
}

function FoodsPage({ foods, onNew, onEdit }) {
  const total = foods.reduce((sum, food) => sum + food.total_stock_kg, 0);
  const critical = foods.filter((food) => food.stock_status === "COMPRAR URGENTE").length;
  const low = foods.filter((food) => food.stock_status === "STOCK BAJO").length;
  return <>
    <div className="page-heading page-heading-row"><div><div className="eyebrow"><span className="eyebrow-line" /> INVENTARIO Y CONSUMO</div><h1>Alimentos</h1><p>Stock actual, consumo diario estimado y autonomía.</p></div><button className="button button-green" onClick={onNew}><Plus size={17} /> Agregar alimento</button></div>
    <div className="food-summary">
      <div className="food-summary-card"><span className="food-summary-icon green-tint"><Wheat size={18} /></span><div><span>Stock total</span><b>{number(total, 0)} <small>kg</small></b></div></div>
      <div className="food-summary-card"><span className="food-summary-icon red-tint"><AlertCircle size={18} /></span><div><span>Compra urgente</span><b>{critical} <small>productos</small></b></div></div>
      <div className="food-summary-card"><span className="food-summary-icon amber-tint"><ArrowDownRight size={18} /></span><div><span>Stock bajo</span><b>{low} <small>productos</small></b></div></div>
    </div>
    <section className="panel list-panel">
      <div className="panel-heading food-list-heading"><div><h2>Inventario de alimentos</h2><p>La autonomía se recalcula según los animales activos asociados.</p></div><span className="inventory-count">{foods.length} productos</span></div>
      <div className="table-scroll"><table className="data-table food-table"><thead><tr><th>ALIMENTO</th><th>CATEGORÍA</th><th>STOCK</th><th>CONSUMO DIARIO</th><th>AUTONOMÍA</th><th>ESTADO</th><th></th></tr></thead><tbody>
        {foods.map((food) => <tr key={food.id}><td><span className="food-name-icon"><Wheat size={16} /></span><b>{food.name}</b></td><td>{food.category || "Uso general"}</td><td><b>{number(food.bags, 1)}</b> bolsas <small className="sub-cell">{number(food.total_stock_kg, 0)} kg total</small></td><td>{number(food.daily_consumption_kg, 1)} <small>kg/día</small></td><td>{food.autonomy_days == null ? "—" : `${number(food.autonomy_days, 1)} días`}</td><td><span className={`status-pill ${food.stock_status === "COMPRAR URGENTE" ? "status-red" : food.stock_status === "STOCK BAJO" ? "status-amber" : food.stock_status === "OK" ? "status-green" : "status-neutral"}`}>{food.stock_status}</span></td><td><button className="edit-button" onClick={() => onEdit(food)}>Actualizar stock</button></td></tr>)}
        {foods.length === 0 && <tr><td colSpan="7"><div className="empty-table">No hay alimentos registrados. Agrega el primero para comenzar.</div></td></tr>}
      </tbody></table></div>
      <div className="table-bottom"><span>Stock total registrado: <b>{number(total, 0)} kg</b></span><span>Los cambios se reflejan en el tablero.</span></div>
    </section>
    <div className="method-note"><div className="note-icon"><ClipboardList size={17} /></div><p><b>Cómo se calcula la autonomía</b><span>Kilos de stock ÷ consumo diario estimado. Configura el consumo por animal y día al editar cada alimento. Para productos de uso general, asigna una categoría para que el consumo se vincule al rodeo.</span></p></div>
  </>;
}

function formatDate(value) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("es-AR", { day: "2-digit", month: "short", year: "numeric" });
}

function Modal({ children, onClose }) {
  useEffect(() => {
    const handleKey = (event) => { if (event.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKey);
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", handleKey); document.body.style.overflow = ""; };
  }, [onClose]);
  return <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section className="modal" role="dialog" aria-modal="true">{children}</section></div>;
}

function FormShell({ title, subtitle, onCancel, children, onSubmit, submitLabel = "Guardar" }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    for (const key of ["bags", "kg_per_bag", "consumption_per_animal_day", "untracked_animals", "kg"]) {
      if (key in values) values[key] = Number(values[key]);
    }
    if ("birth_date" in values && !values.birth_date) values.birth_date = null;
    try { await onSubmit(values); }
    catch (reason) { setError(reason.message || "No se pudieron guardar los cambios."); }
    finally { setSaving(false); }
  }
  return <form onSubmit={submit}><div className="modal-header"><div className="modal-symbol"><ClipboardList size={19} /></div><div><h2>{title}</h2><p>{subtitle}</p></div><button type="button" className="icon-button modal-close" onClick={onCancel} aria-label="Cerrar"><X size={18} /></button></div><div className="modal-body">{children}{error && <div className="form-error"><AlertCircle size={16} />{error}</div>}</div><div className="modal-footer"><button type="button" className="button button-outline" onClick={onCancel}>Cancelar</button><button className="button button-green" disabled={saving}>{saving ? "Guardando…" : submitLabel}</button></div></form>;
}

function AnimalForm({ onSave, onCancel }) {
  return <FormShell title="Registrar animal" subtitle="Agrega una nueva ficha al rodeo." onSubmit={onSave} onCancel={onCancel} submitLabel="Crear ficha">
    <label className="form-label">Identificación<input name="identifier" required autoFocus placeholder="Ej. 564 o caravana" /></label>
    <label className="form-label">Categoría<select name="category" required defaultValue="Iniciación">{animalCategories.map((category) => <option key={category}>{category}</option>)}</select></label>
    <div className="form-grid"><label className="form-label">Fecha de nacimiento <span className="optional">Opcional</span><input name="birth_date" type="date" /></label></div>
    <label className="form-label">Observaciones <span className="optional">Opcional</span><textarea name="notes" rows="2" placeholder="Notas de identificación…" /></label>
  </FormShell>;
}

function WeightForm({ animal, onSave, onCancel }) {
  return <FormShell title="Registrar pesaje" subtitle={`Nueva medición para el animal ${animal.identifier}.`} onSubmit={onSave} onCancel={onCancel} submitLabel="Guardar pesaje">
    <div className="form-grid"><label className="form-label">Fecha<input name="weighed_on" type="date" defaultValue={today()} required /></label><label className="form-label">Peso (kg)<input name="kg" type="number" step="0.01" min="0.01" placeholder="0,00" required /></label></div>
    <div className="form-hint">Se recalcularán automáticamente el peso actual y la ganancia diaria.</div>
  </FormShell>;
}

function EventForm({ animal, onSave, onCancel }) {
  return <FormShell title="Registrar evento" subtitle={`Trazabilidad del animal ${animal.identifier}.`} onSubmit={onSave} onCancel={onCancel} submitLabel="Guardar evento">
    <div className="form-grid"><label className="form-label">Fecha<input name="event_date" type="date" defaultValue={today()} required /></label><label className="form-label">Tipo de evento<select name="event_type" defaultValue="Tratamiento">{eventTypes.map((type) => <option key={type}>{type}</option>)}</select></label></div>
    <label className="form-label">Observaciones <span className="optional">Opcional</span><textarea name="notes" rows="3" placeholder="Detalle del evento…" /></label>
    <div className="form-hint">Faena, muerte, baja, abigeato o venta marcarán al animal como inactivo.</div>
  </FormShell>;
}

function FoodForm({ food, onSave, onCancel }) {
  return <FormShell title={food ? "Actualizar alimento" : "Agregar alimento"} subtitle={food ? `Ajusta el stock de ${food.name}.` : "Registra un producto en el inventario."} onSubmit={onSave} onCancel={onCancel} submitLabel={food ? "Guardar cambios" : "Agregar alimento"}>
    <label className="form-label">Nombre del alimento<input name="name" required defaultValue={food?.name || ""} placeholder="Ej. Iniciador" /></label>
    <label className="form-label">Categoría asociada<select name="category" defaultValue={food?.category || "Iniciación"}>{foodCategories.map((category) => <option key={category}>{category}</option>)}</select></label>
    <div className="form-grid"><label className="form-label">Bolsas en stock<input name="bags" type="number" min="0" step="0.1" required defaultValue={food?.bags ?? 0} /></label><label className="form-label">Kilos por bolsa<input name="kg_per_bag" type="number" min="0" step="0.1" required defaultValue={food?.kg_per_bag ?? 25} /></label></div>
    <label className="form-label">Consumo por animal / día <span className="optional">kg</span><input name="consumption_per_animal_day" type="number" min="0" step="0.1" required defaultValue={food?.consumption_per_animal_day ?? 2} /></label>
    <label className="form-label">Animales sin ficha individual<input name="untracked_animals" type="number" min="0" step="1" required defaultValue={food?.untracked_animals ?? 0} /><span className="form-help">Se suman a los animales activos registrados en la categoría asociada.</span></label>
  </FormShell>;
}

export default App;
