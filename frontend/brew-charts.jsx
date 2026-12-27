import React from 'react';
import { createRoot } from 'react-dom/client';
import { Area, AreaChart, ChartTooltip, ComposedChart, Deadline, Grid, Line, YAxis } from '@bklit/ui';
import { curveLinear, curveStepAfter } from 'd3-shape';
import '@bklit/ui/styles.css';

const colors = { temp: '#d2edaa', target: '#f4bc79', weight: '#bfa7ff', volume: '#91cbff' };
const units = { temp: '°C', target: '°C', weight: 'g', volume: 'ml' };
const clock = ms => {
  const seconds = Math.floor(ms / 1000);
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
};
const labels = point => clock(point.date.getTime());
const axis = {
  temp: v => v + '°',
  weight: v => v + ' g',
  volume: v => v + ' ml',
};

function Reading({ name, value, signal }) {
  return <div className="brew-reading" style={{ '--series-color': colors[signal] }}>
    <i aria-hidden="true" /><span>{name}</span>
    <b dir="ltr">{Number.isFinite(value) ? value.toFixed(1) + ' ' + units[signal] : '—'}</b>
  </div>;
}

function BrewChart({ signal, data, pours, names, end, selected }) {
  const overview = signal === 'temp';
  const Chart = overview ? ComposedChart : AreaChart;
  const legend = overview ? ['temp', 'target', 'weight', 'volume'] : [signal];
  const domains = overview ? { left: [0, 110], amount: [0, 260] } : undefined;
  const last = data.at(-1);
  const color = colors[signal];
  const yMaximum = { temp: 100, weight: 220, volume: 248 }[signal];
  return <article className={'brew-panel ' + (selected ? 'selected' : '')} data-brew-chart={signal}>
    <div className="brew-panel-title">
      <h2>{names[overview ? 'overview' : signal]}</h2>
      <div className="brew-series-legend">
        {legend.map(key => <Reading key={key} name={names[key]} value={last?.[key]} signal={key} />)}
      </div>
    </div>
    <div className="brew-plot" dir="ltr">
      {data.length > 1 ? <Chart data={data}
        xDomain={[new Date(0), new Date(end)]} xDomainSlotCount={data.length}
        yDomains={domains} yScaleDomainMax={yMaximum} yDomainTween={!overview} animationDuration={0}
        margin={{ top: 22, right: overview ? 60 : 28, bottom: 28, left: 57 }} aspectRatio={undefined}
        style={{ width: '100%', height: '100%' }}>
        <Grid horizontal vertical={false} stroke="#34313b" strokeDasharray="3 5" />
        {pours.map(([ms, number]) => <Deadline key={ms} date={new Date(ms)}
          color="#b4a9c9" label={String(number)} fillType="none" strokeDasharray="2 4" />)}
        {overview ? <>
          <Line dataKey="volume" yAxisId="amount" stroke={colors.volume} strokeWidth={2}
            curve={curveLinear} animate={false} fadeEdges={false} connectNulls={false} />
          <Line dataKey="weight" yAxisId="amount" stroke={colors.weight} strokeWidth={2}
            curve={curveLinear} animate={false} fadeEdges={false} connectNulls={false} />
          <Line dataKey="target" stroke={colors.target} strokeDasharray="5 5" strokeWidth={1.5}
            curve={curveStepAfter} animate={false} fadeEdges={false} connectNulls={false} />
          <Line dataKey="temp" stroke={color} strokeWidth={2.1} glow={{ blur: 4, opacity: .22 }}
            curve={curveLinear} animate={false} fadeEdges={false} connectNulls={false} />
        </> : <Area dataKey={signal} fill={color} fillOpacity={.22} stroke={color} strokeWidth={2}
          curve={curveLinear} animate={false} />}
        <YAxis numTicks={3} formatValue={axis[signal]} />
        {overview && <YAxis yAxisId="amount" orientation="right" numTicks={3}
          formatValue={value => value + ' g · ml'} />}
        <ChartTooltip showDatePill={false} indicatorColor="#b4a9c9" content={({ point }) => (
          <div className="brew-tooltip">
            <strong dir="ltr">{labels(point)}</strong>
            {Object.keys(colors).map(key => <Reading key={key} name={names[key]} signal={key} value={point[key]} />)}
          </div>
        )} />
      </Chart> : <p className="brew-empty">{names.noData}</p>}
      <div className="brew-time-axis" aria-label={names.time} style={{ '--axis-right': overview ? '60px' : '28px' }}>
        {[0, 1, 2, 3, 4].map(index => <span key={index}>{clock(end * index / 4)}</span>)}
      </div>
    </div>
  </article>;
}

const temperatureRoot = createRoot(document.getElementById('brew-temperature'));
const measurementRoot = createRoot(document.getElementById('brew-charts'));
window.renderBrewCharts = ({ points, events, names, duration, signal }) => {
  const data = points.map(p => ({ date: new Date(p[0]), volume: p[4], weight: p[5], temp: p[6], target: p[7] }));
  const pours = events.filter(e => e[1] === 'RX' && e[2] === 40510).map((e, i) => [e[0], i + 1]);
  const end = Math.max(1000, duration, data.at(-1)?.date.getTime() || 0);
  const chart = (key, index) => (
    <BrewChart key={key} signal={key} names={names} data={data} pours={pours} end={end}
      selected={signal === [6, 5, 4][index]} />
  );
  temperatureRoot.render(chart('temp', 0));
  measurementRoot.render(<>{chart('weight', 1)}{chart('volume', 2)}</>);
};
