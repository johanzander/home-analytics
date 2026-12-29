import { useState, useEffect } from 'react';
import './Comparison.css';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Maj', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dec'];
const YEAR_COLORS = ['#84b9f3', '#338ced', '#1757ac']; // oldest to newest
// Below 1 kWh the estimate is only noise.
const hasEstimate = (cell) => cell?.estimated_kwh >= 1;

const formatKwh = (value) =>
  value === null || value === undefined ? '–' : Math.round(value).toLocaleString('sv-SE');

const formatChange = (from, to) => {
  if (!from || to === null || to === undefined) return '–';
  const pct = Math.round((to / from - 1) * 100);
  return `${pct > 0 ? '+' : pct < 0 ? '−' : ''}${Math.abs(pct)} %`;
};

function niceStep(max) {
  const raw = Math.max(max, 1) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map(m => m * magnitude).find(s => s >= raw);
}

function Chart({ area, years, colors }) {
  const [hover, setHover] = useState(null);
  const width = 960, height = 320, left = 56, top = 16, bottom = 32;
  const plotHeight = height - top - bottom;
  const band = (width - left) / 12;
  const barWidth = Math.min(22, (band - 16) / years.length - 2);
  const max = Math.max(0, ...years.flatMap(y => area.years[y].map(m => m?.kwh ?? 0)));
  const step = niceStep(max);
  const top_value = Math.max(step, Math.ceil(max / step) * step);
  const y = value => top + plotHeight * (1 - value / top_value);
  const ticks = Array.from({ length: Math.round(top_value / step) + 1 }, (_, i) => i * step);

  return (
    <div className="compare-chart" onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${area.name}, kWh per månad och år`}>
        <defs>
          <pattern id="compare-stripes" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="2.5" height="6" fill="#fff" />
          </pattern>
        </defs>
        {ticks.map(tick => (
          <g key={tick}>
            <line x1={left} x2={width} y1={y(tick)} y2={y(tick)} className="compare-grid" />
            <text x={left - 8} y={y(tick) + 4} textAnchor="end">{tick.toLocaleString('sv-SE')}</text>
          </g>
        ))}
        {MONTHS.map((label, m) => {
          const x0 = left + m * band + (band - years.length * (barWidth + 2) + 2) / 2;
          return (
            <g key={label}>
              {hover === m && <rect x={left + m * band} y={top} width={band} height={plotHeight} className="compare-hover" />}
              {years.map((year, i) => {
                const cell = area.years[year][m];
                if (!cell || cell.kwh <= 0) return null;
                const x = x0 + i * (barWidth + 2);
                const h = y(0) - y(cell.kwh);
                const r = Math.min(4, h);
                const shape = `M${x},${y(0)} v${-(h - r)} q0,${-r} ${r},${-r} h${barWidth - 2 * r} q${r},0 ${r},${r} v${h - r} z`;
                return (
                  <g key={year}>
                    <path d={shape} fill={colors[i]} opacity={cell.ongoing ? 0.5 : 1} />
                    {hasEstimate(cell) && (
                      <>
                        <clipPath id={`compare-estimate-${year}-${m}`}>
                          <rect x={x} y={y(cell.kwh)} width={barWidth} height={h * Math.min(1, cell.estimated_kwh / cell.kwh)} />
                        </clipPath>
                        <path d={shape} fill="url(#compare-stripes)" clipPath={`url(#compare-estimate-${year}-${m})`} />
                      </>
                    )}
                  </g>
                );
              })}
              <text x={left + (m + 0.5) * band} y={height - 10} textAnchor="middle">{label}</text>
              <rect
                x={left + m * band} y={top} width={band} height={plotHeight + bottom}
                fill="transparent" onMouseEnter={() => setHover(m)}
              />
            </g>
          );
        })}
      </svg>
      {hover !== null && (
        <div
          className="compare-tooltip"
          style={{
            left: `${((left + (hover + 0.5) * band) / width) * 100}%`,
            transform: `translateX(${hover < 2 ? '0' : hover > 9 ? '-100%' : '-50%'})`,
          }}
        >
          <strong>{MONTHS[hover]}</strong>
          {years.map((year, i) => {
            const cell = area.years[year][hover];
            return (
              <div key={year}>
                <span className="compare-swatch" style={{ background: colors[i] }} />
                {year}: {cell ? `${formatKwh(cell.kwh)} kWh` : 'ingen data'}
                {hasEstimate(cell) && <em>, varav {formatKwh(cell.estimated_kwh)} uppskattat</em>}
                {cell?.ongoing && <em> (hittills)</em>}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

const PART_COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600'];

function Breakdown({ area, years }) {
  const [year, setYear] = useState(years.at(-1));
  const [hover, setHover] = useState(null);
  const width = 960, height = 320, left = 56, top = 16, bottom = 32;
  const plotHeight = height - top - bottom;
  const band = (width - left) / 12;
  const barWidth = 36;
  const parts = area.parts;
  const cellsOf = m => parts.map(p => p.years[year][m]);
  const sumOf = m => cellsOf(m).reduce((sum, c) => sum + (c?.kwh ?? 0), 0);
  // Same scale for every year, so switching year is comparable.
  const max = Math.max(...years.flatMap(yr => MONTHS.map((_, m) => parts.reduce((s, p) => s + (p.years[yr][m]?.kwh ?? 0), 0))));
  const step = niceStep(max);
  const topValue = Math.max(step, Math.ceil(max / step) * step);
  const y = value => top + plotHeight * (1 - value / topValue);
  const ticks = Array.from({ length: Math.round(topValue / step) + 1 }, (_, i) => i * step);
  const partTotals = parts.map(p => p.years[year].reduce((sum, c) => sum + (c?.kwh ?? 0), 0));
  const total = partTotals.reduce((a, b) => a + b, 0);
  const share = kwh => (total > 0 ? `${Math.round((kwh / total) * 100)} %` : '–');
  const ongoing = parts.some(p => p.years[year].some(c => c?.ongoing));

  return (
    <div className="compare-card">
      <div className="compare-card-header">
        <h3>Värmepumpens fördelning {year}, kWh per månad</h3>
        <div className="compare-areas compare-years" role="group" aria-label="Välj år">
          {years.map(yr => (
            <button key={yr} className={yr === year ? 'active' : ''} aria-pressed={yr === year} onClick={() => setYear(yr)}>{yr}</button>
          ))}
        </div>
      </div>
      <div className="compare-legend">
        {parts.map((p, i) => (
          <span key={p.key}><span className="compare-swatch" style={{ background: PART_COLORS[i] }} />{p.name}</span>
        ))}
      </div>
      <div className="compare-chart-wrapper">
        <div className="compare-chart" onMouseLeave={() => setHover(null)}>
          <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Värmepumpens fördelning ${year}, kWh per månad`}>
            {ticks.map(tick => (
              <g key={tick}>
                <line x1={left} x2={width} y1={y(tick)} y2={y(tick)} className="compare-grid" />
                <text x={left - 8} y={y(tick) + 4} textAnchor="end">{tick.toLocaleString('sv-SE')}</text>
              </g>
            ))}
            {MONTHS.map((label, m) => {
              let base = 0;
              return (
                <g key={label}>
                  {hover === m && <rect x={left + m * band} y={top} width={band} height={plotHeight} className="compare-hover" />}
                  {cellsOf(m).map((cell, i) => {
                    if (!cell || cell.kwh <= 0) return null;
                    const y1 = y(base), y0 = y(base + cell.kwh);
                    const gap = base > 0 ? 2 : 0;
                    base += cell.kwh;
                    return (
                      <rect
                        key={parts[i].key} x={left + m * band + (band - barWidth) / 2} y={y0}
                        width={barWidth} height={Math.max(0.5, y1 - y0 - gap)}
                        fill={PART_COLORS[i]} opacity={cell.ongoing ? 0.5 : 1}
                      />
                    );
                  })}
                  <text x={left + (m + 0.5) * band} y={height - 10} textAnchor="middle">{label}</text>
                  <rect
                    x={left + m * band} y={top} width={band} height={plotHeight + bottom}
                    fill="transparent" onMouseEnter={() => setHover(m)}
                  />
                </g>
              );
            })}
          </svg>
          {hover !== null && (
            <div
              className="compare-tooltip"
              style={{
                left: `${((left + (hover + 0.5) * band) / width) * 100}%`,
                transform: `translateX(${hover < 2 ? '0' : hover > 9 ? '-100%' : '-50%'})`,
              }}
            >
              <strong>{MONTHS[hover]} {year}</strong>
              {cellsOf(hover).map((cell, i) => (
                <div key={parts[i].key}>
                  <span className="compare-swatch" style={{ background: PART_COLORS[i] }} />
                  {parts[i].name}: {cell ? `${formatKwh(cell.kwh)} kWh` : 'ingen data'}
                  {hasEstimate(cell) && <em>, varav {formatKwh(cell.estimated_kwh)} uppskattat</em>}
                </div>
              ))}
              {cellsOf(hover).some(Boolean) && (
                <div className="compare-tooltip-total">
                  Totalt: {formatKwh(sumOf(hover))} kWh
                  {cellsOf(hover).some(c => c?.ongoing) && <em> (hittills)</em>}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
      <div className="compare-table-wrapper">
        <table className="compare-table">
          <thead>
            <tr>
              <th>Månad</th>
              {parts.map(p => <th key={p.key}>{p.name}</th>)}
              <th>Summa</th>
            </tr>
          </thead>
          <tbody>
            {MONTHS.map((label, m) => {
              const cells = cellsOf(m);
              return (
                <tr key={label}>
                  <td>{label}</td>
                  {cells.map((cell, i) => (
                    <td key={parts[i].key}>
                      {formatKwh(cell?.kwh)}
                      {hasEstimate(cell) && <div className="compare-estimate">varav {formatKwh(cell.estimated_kwh)} uppskattat</div>}
                    </td>
                  ))}
                  <td>{cells.some(Boolean) ? formatKwh(sumOf(m)) : '–'}{cells.some(c => c?.ongoing) && '*'}</td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr>
              <td>Summa</td>
              {partTotals.map((kwh, i) => <td key={parts[i].key}>{formatKwh(kwh)}<div className="compare-estimate">{share(kwh)}</div></td>)}
              <td>{formatKwh(total)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      {ongoing && <p className="compare-notes">* Pågående månad, ingår i summan hittills.</p>}
    </div>
  );
}

function Comparison() {
  const currentYear = new Date().getFullYear();
  const [report, setReport] = useState(null);
  const [areaKey, setAreaKey] = useState('varmepump');
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`./api/report/compare?start_year=${currentYear - 2}&end_year=${currentYear}`, { signal: controller.signal })
      .then(async response => {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.detail || 'Kunde inte hämta jämförelsen');
        setReport(data);
      })
      .catch(err => { if (err.name !== 'AbortError') setError(err.message); });
    return () => controller.abort();
  }, [currentYear]);

  const area = report?.areas.find(a => a.key === areaKey) ?? report?.areas[0];
  const years = area ? report.years.filter(y => area.years[y].some(Boolean)) : [];
  const colors = years.map(y => YEAR_COLORS[YEAR_COLORS.length - 1 - (currentYear - y)]);
  const [prev, last] = years.length > 1 ? years.slice(-2) : [];

  // Year totals are only comparable over months that every shown year has in full.
  const comparable = area
    ? MONTHS.map((_, m) => m).filter(m => years.every(y => area.years[y][m] && !area.years[y][m].ongoing))
    : [];
  const totals = years.map(y => comparable.reduce((sum, m) => sum + area.years[y][m].kwh, 0));
  const cells = years.flatMap(y => area.years[y].filter(Boolean));

  return (
    <div className="monthly-report">
      <div className="page-header">
        <div className="page-header-left">
          <h1 className="page-title">Jämförelse</h1>
          <p className="page-subtitle">Förbrukning månad för månad, år mot år</p>
        </div>
      </div>

      {error && <div className="error-card"><span>{error}</span></div>}
      {!report && !error && <div className="loading-indicator"><div className="loading-spinner"></div></div>}

      {area && (
        <>
          <div className="compare-areas" role="group" aria-label="Välj del">
            {report.areas.map(a => (
              <button
                key={a.key}
                className={a.key === area.key ? 'active' : ''}
                aria-pressed={a.key === area.key}
                onClick={() => setAreaKey(a.key)}
              >
                {a.name}
              </button>
            ))}
          </div>

          {years.length === 0 ? <div className="empty-state"><p>Ingen data</p></div> : (
            <div className="compare-card">
              <div className="compare-card-header">
                <h3>{area.name}, kWh per månad</h3>
                <div className="compare-legend">
                  {years.map((year, i) => (
                    <span key={year}><span className="compare-swatch" style={{ background: colors[i] }} />{year}</span>
                  ))}
                </div>
              </div>
              <div className="compare-chart-wrapper">
                <Chart area={area} years={years} colors={colors} />
              </div>

              <div className="compare-table-wrapper">
                <table className="compare-table">
                  <thead>
                    <tr>
                      <th>Månad</th>
                      {years.map(year => <th key={year}>{year}</th>)}
                      {prev && <th>{prev} → {last}</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {MONTHS.map((label, m) => {
                      const a = prev && area.years[prev][m];
                      const b = last && area.years[last][m];
                      const partial = a?.ongoing || b?.ongoing;
                      return (
                        <tr key={label}>
                          <td>{label}</td>
                          {years.map(year => {
                            const cell = area.years[year][m];
                            return (
                              <td key={year}>
                                {formatKwh(cell?.kwh)}{cell?.ongoing && '*'}
                                {hasEstimate(cell) && (
                                  <div className="compare-estimate">varav {formatKwh(cell.estimated_kwh)} uppskattat</div>
                                )}
                              </td>
                            );
                          })}
                          {prev && <td>{partial ? '–' : formatChange(a?.kwh, b?.kwh)}</td>}
                        </tr>
                      );
                    })}
                  </tbody>
                  {comparable.length > 0 && (
                    <tfoot>
                      <tr>
                        <td>Summa{comparable.length < 12 && ` (${comparable.length} jämförbara mån)`}</td>
                        {totals.map((total, i) => <td key={years[i]}>{formatKwh(total)}</td>)}
                        {prev && <td>{formatChange(totals.at(-2), totals.at(-1))}</td>}
                      </tr>
                    </tfoot>
                  )}
                </table>
              </div>
              <p className="compare-notes">
                {cells.some(hasEstimate) && <>Den randiga delen av en stapel är uppskattad: mätvärden saknas runt månadsskiftet, så fördelningen mellan månaderna är beräknad. Månadernas sammanlagda förbrukning är uppmätt. </>}
                {cells.some(c => c.ongoing) && <>* Pågående månad (ljusare stapel), ingår inte i summan. </>}
                {area.key === 'totalt' && <>Avser köpt el från nätet. Egen solel ingår inte.</>}
                {area.key === 'ovrigt' && <>Övrigt är beräknat: köpt el + solel − såld el − de uppmätta delarna. Därför är den uppskattade delen ett högsta värde.</>}
              </p>
            </div>
          )}
          {area.parts && years.length > 0 && <Breakdown area={area} years={years} />}
        </>
      )}
    </div>
  );
}

export default Comparison;
