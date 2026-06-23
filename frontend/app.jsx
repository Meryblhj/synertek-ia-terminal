const { useState, useEffect } = React;
const { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  LineChart, Line, AreaChart, Area
} = Recharts;

// --- 1. Fake Mock Data (aligned with our Python backend CadenceAnalyzer) ---
const mockVessels = [
  {
    vessel_name: "MV Grain Carrier",
    cargo_type: "wheat",
    total_tonnage: 45000,
    discharge_days: 15,
    cadence: 3000.0,
    efficiency: 90.2,
    truck_rollout: 84,
    daily_data: [
      { day: 'Day 1', tonnes: 2800, trucks: 78 },
      { day: 'Day 2', tonnes: 3100, trucks: 85 },
      { day: 'Day 3', tonnes: 3250, trucks: 92 },
      { day: 'Day 4', tonnes: 3050, trucks: 80 },
      { day: 'Day 5', tonnes: 3400, trucks: 95 },
    ]
  },
  {
    vessel_name: "MV Harvest Moon",
    cargo_type: "corn",
    total_tonnage: 38000,
    discharge_days: 12,
    cadence: 3166.7,
    efficiency: 94.5,
    truck_rollout: 90,
    daily_data: [
      { day: 'Day 1', tonnes: 3100, trucks: 88 },
      { day: 'Day 2', tonnes: 3250, trucks: 93 },
      { day: 'Day 3', tonnes: 3350, trucks: 97 },
      { day: 'Day 4', tonnes: 3150, trucks: 89 },
      { day: 'Day 5', tonnes: 3350, trucks: 95 },
    ]
  },
  {
    vessel_name: "MV Golden Fields",
    cargo_type: "barley",
    total_tonnage: 52000,
    discharge_days: 18,
    cadence: 2888.9,
    efficiency: 93.4,
    truck_rollout: 78,
    daily_data: [
      { day: 'Day 1', tonnes: 2700, trucks: 72 },
      { day: 'Day 2', tonnes: 3000, trucks: 82 },
      { day: 'Day 3', tonnes: 3100, trucks: 85 },
      { day: 'Day 4', tonnes: 2650, trucks: 68 },
      { day: 'Day 5', tonnes: 3100, trucks: 84 },
    ]
  }
];

// --- 2. Components ---

const KPICard = ({ title, value, unit, delayClass }) => (
  <div className={`card animate-fade-in ${delayClass}`}>
    <div className="kpi-title">{title}</div>
    <div className="kpi-value">
      {value}<span>{unit}</span>
    </div>
  </div>
);

const VesselTable = ({ data }) => {
  const getStatusClass = (efficiency) => {
    if (efficiency >= 93) return 'status-high';
    if (efficiency >= 90) return 'status-med';
    return 'status-low';
  };

  return (
    <div className="card animate-fade-in delay-2">
      <h2 className="section-title">Active Discharge Operations</h2>
      <div style={{ overflowX: 'auto' }}>
        <table className="vessel-table">
          <thead>
            <tr>
              <th>Vessel</th>
              <th>Cargo</th>
              <th>Tonnage</th>
              <th>Cadence</th>
              <th>Efficiency</th>
            </tr>
          </thead>
          <tbody>
            {data.map((v, i) => (
              <tr key={i}>
                <td style={{ fontWeight: 500, color: '#f8fafc' }}>{v.vessel_name}</td>
                <td style={{ textTransform: 'capitalize' }}>{v.cargo_type}</td>
                <td>{v.total_tonnage.toLocaleString()} t</td>
                <td>{v.cadence.toLocaleString()} t/d</td>
                <td>
                  <span className={`status-indicator ${getStatusClass(v.efficiency)}`}></span>
                  {v.efficiency}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

const DischargeChart = ({ data }) => {
  // We'll chart the first vessel's daily data for the demo
  const chartData = data[0].daily_data;
  
  return (
    <div className="card animate-fade-in delay-3">
      <h2 className="section-title">Discharge Rates: {data[0].vessel_name}</h2>
      <div className="chart-container">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="colorTonnes" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <XAxis dataKey="day" stroke="#94a3b8" fontSize={12} />
            <YAxis stroke="#94a3b8" fontSize={12} />
            <Tooltip 
              contentStyle={{ backgroundColor: '#1e293b', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px' }}
              itemStyle={{ color: '#f8fafc' }}
            />
            <Area type="monotone" dataKey="tonnes" stroke="#3b82f6" strokeWidth={3} fillOpacity={1} fill="url(#colorTonnes)" />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

// --- 3. Main App ---

const App = () => {
  // Calculate fleet aggregates
  const fleetCadence = (mockVessels.reduce((acc, v) => acc + v.cadence, 0) / mockVessels.length).toFixed(1);
  const fleetEfficiency = (mockVessels.reduce((acc, v) => acc + v.efficiency, 0) / mockVessels.length).toFixed(1);
  const activeVessels = mockVessels.length;

  return (
    <div className="dashboard-container">
      <header>
        <h1>Cereal Terminal Analytics</h1>
        <div className="badge">Live Operations</div>
      </header>

      <div className="kpi-grid">
        <KPICard title="Active Vessels" value={activeVessels} unit="ships" delayClass="delay-1" />
        <KPICard title="Fleet Mean Cadence" value={Number(fleetCadence).toLocaleString()} unit="t/day" delayClass="delay-2" />
        <KPICard title="Fleet Efficiency" value={fleetEfficiency} unit="%" delayClass="delay-3" />
      </div>

      <div className="content-grid">
        <VesselTable data={mockVessels} />
        <DischargeChart data={mockVessels} />
      </div>
    </div>
  );
};

// Render
const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
