import { useEffect, useId, useRef, useState } from 'react';
import type { Dataset, FilterKey, Filters } from '../types';
import { yearRange } from '../lib/data';

interface Props {
  data: Dataset;
  filters: Filters;
  /** Which filters to show; the others keep their values but are not shown. */
  show: FilterKey[];
  onChange: (f: Filters) => void;
}

function Chip({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (v: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const id = useId();
  const selectedIndex = Math.max(0, options.findIndex((o) => o.value === value));

  useDismiss(root, open, () => setOpen(false));
  useEffect(() => { if (open) list.current?.focus(); }, [open]);
  useEffect(() => {
    if (open) list.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [open, active]);

  const show = (index = selectedIndex) => { setActive(index); setOpen(true); };
  const hide = () => { setOpen(false); trigger.current?.focus(); };
  const choose = (i: number) => { if (options[i].value !== value) onChange(options[i].value); hide(); };

  const onTriggerKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); show(); }
  };
  const onListKey = (e: React.KeyboardEvent) => {
    const last = options.length - 1;
    const moves: Record<string, number> = {
      ArrowDown: Math.min(active + 1, last), ArrowUp: Math.max(active - 1, 0),
      Home: 0, End: last, PageDown: Math.min(active + 8, last), PageUp: Math.max(active - 8, 0),
    };
    if (e.key in moves) { e.preventDefault(); setActive(moves[e.key]); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(active); }
    else if (e.key === 'Escape') { e.preventDefault(); hide(); }
    else if (e.key === 'Tab') setOpen(false);
  };

  return (
    <div className="chip chip-popover" ref={root}>
      <button
        type="button" className="chip-trigger" ref={trigger}
        aria-haspopup="listbox" aria-expanded={open} aria-controls={`${id}-list`}
        onClick={() => (open ? setOpen(false) : show())} onKeyDown={onTriggerKey}
      >
        <span className="chip-label">{label}</span>
        <span className="chip-value">{options[selectedIndex]?.label}</span>
        <Chevron />
      </button>
      {open && (
        <ul
          className="popover listbox" role="listbox" id={`${id}-list`} ref={list} tabIndex={-1}
          aria-label={label} aria-activedescendant={`${id}-opt-${active}`} onKeyDown={onListKey}
        >
          {options.map((o, i) => (
            <li
              key={o.value} id={`${id}-opt-${i}`} data-index={i} role="option"
              aria-selected={i === selectedIndex} className={i === active ? 'active' : undefined}
              onPointerMove={() => setActive(i)} onClick={() => choose(i)}
            >
              <span>{o.label}</span>
              {i === selectedIndex && <Check />}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// Close a popover on a pointer press outside it or on Escape.
function useDismiss(ref: React.RefObject<HTMLElement | null>, open: boolean, close: () => void) {
  const onClose = useRef(close);
  onClose.current = close;
  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node)) onClose.current(); };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose.current(); };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [ref, open]);
}

function Check() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" className="option-check">
      <path d="M3 7.5 L6 10.5 L11 4" fill="none" stroke="currentColor" strokeWidth="1.75" />
    </svg>
  );
}

function Chevron() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" className="chip-chevron">
      <path d="M3 4.5 L6 7.5 L9 4.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

function categoryOptions(labels: string[], allLabel = 'All') {
  return [{ value: '', label: allLabel }, ...labels.map((l, i) => ({ value: String(i), label: l }))];
}

const toIndex = (v: string) => (v === '' ? null : Number(v));

export function FilterBar({ data, filters, show, onChange }: Props) {
  const { meta } = data;
  const years = yearRange({ from: meta.years[0], to: meta.years[1] });
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  const has = (k: FilterKey) => show.includes(k);
  // Defaults for the shown filters; resetting leaves the hidden ones alone.
  const defaults: Partial<Filters> = {
    ...(has('years') && { from: meta.years[0], to: meta.years[1] }),
    ...(has('orgs') && { orgs: [] }),
    ...(has('onset') && { onset: null }),
    ...(has('sex') && { sex: null }),
    ...(has('age') && { age: null }),
  };
  const isDefault = Object.entries(defaults).every(([k, v]) => {
    const cur = filters[k as keyof Filters];
    return Array.isArray(v) ? (cur as number[]).length === 0 : cur === v;
  });

  if (!show.length) return null;
  return (
    <div className="filters" role="group" aria-label="Filters">
      {has('years') && <Chip
        label="From" value={String(filters.from)}
        options={years.filter((y) => y <= filters.to).map((y) => ({ value: String(y), label: String(y) }))}
        onChange={(v) => set({ from: Number(v) })}
      />}
      {has('years') && <Chip
        label="To" value={String(filters.to)}
        options={years.filter((y) => y >= filters.from).map((y) => ({ value: String(y), label: String(y) }))}
        onChange={(v) => set({ to: Number(v) })}
      />}
      {has('orgs') && <OrganismPicker data={data} selected={filters.orgs} onChange={(orgs) => set({ orgs })} />}
      {has('onset') && <Chip label="Onset" value={filters.onset === null ? '' : String(filters.onset)}
        options={categoryOptions(meta.onsets)} onChange={(v) => set({ onset: toIndex(v) })} />}
      {has('sex') && <Chip label="Sex" value={filters.sex === null ? '' : String(filters.sex)}
        options={categoryOptions(meta.sexes)} onChange={(v) => set({ sex: toIndex(v) })} />}
      {has('age') && <Chip label="Age" value={filters.age === null ? '' : String(filters.age)}
        options={categoryOptions(meta.ageBands, 'All ages')} onChange={(v) => set({ age: toIndex(v) })} />}
      {!isDefault && (
        <button type="button" className="link-button" onClick={() => set(defaults)}>Reset filters</button>
      )}
    </div>
  );
}

function OrganismPicker({ data, selected, onChange }: {
  data: Dataset; selected: number[]; onChange: (orgs: number[]) => void;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  const orgs = data.meta.organisms;

  // Close the popover on an outside click or Escape.
  useEffect(() => {
    const close = (e: Event) => {
      const el = ref.current;
      if (!el?.open) return;
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !el.contains(e.target as Node)) el.open = false;
    };
    document.addEventListener('pointerdown', close);
    document.addEventListener('keydown', close);
    return () => {
      document.removeEventListener('pointerdown', close);
      document.removeEventListener('keydown', close);
    };
  }, []);

  const summary = selected.length === 0 ? `All ${orgs.length}`
    : selected.length === 1 ? orgs[selected[0]].short : `${selected.length} selected`;
  const toggle = (i: number) => onChange(
    selected.includes(i) ? selected.filter((o) => o !== i) : [...selected, i].sort((a, b) => a - b));

  return (
    <details className="chip chip-popover" ref={ref}>
      <summary>
        <span className="chip-label">Organisms</span>
        <span className="chip-value">{summary}</span>
        <Chevron />
      </summary>
      <div className="popover" role="group" aria-label="Organisms">
        <button type="button" className="link-button" onClick={() => onChange([])}>Show all organisms</button>
        {data.meta.groups.map((g) => (
          <fieldset key={g}>
            <legend>{g}</legend>
            {orgs.map((o, i) => o.group !== g ? null : (
              <label key={o.name} className="check">
                <input type="checkbox" checked={selected.includes(i)} onChange={() => toggle(i)} />
                <span className={o.italic ? 'taxon' : undefined}>{o.name}</span>
              </label>
            ))}
          </fieldset>
        ))}
      </div>
    </details>
  );
}
