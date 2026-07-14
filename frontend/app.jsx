const { useState, useEffect, useRef } = React;
const { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  LineChart, Line, AreaChart, Area
} = Recharts;

// --- API Configuration ---
const API_URL = 'http://127.0.0.1:8000';
const CREDENTIALS = {
  username: 'operateur1',
  password: 'synertek2026'
};

// --- Helper for generating realistic daily data from total (similar to api_bridge.py) ---
function simulateDailyData(totalTonnage, startDateStr, endDateStr) {
  const start = new Date(startDateStr);
  const end = new Date(endDateStr);
  let days = Math.max(Math.ceil((end - start) / (1000 * 60 * 60 * 24)), 1);
  
  const dailyAvg = totalTonnage / days;
  let remaining = totalTonnage;
  const dailyData = [];
  
  for (let i = 1; i <= days; i++) {
    let tonnes = i === days ? remaining : Math.round(dailyAvg * (0.9 + Math.random() * 0.2));
    remaining -= tonnes;
    dailyData.push({
      day: `Day ${i}`,
      tonnes: tonnes,
      trucks: Math.round(tonnes / 35) // Assuming ~35t per truck
    });
  }
  
  // Calculate cadence and efficiency mock for UI
  const cadence = totalTonnage / days;
  const efficiency = Math.min(100, Math.max(0, 85 + Math.random() * 10)).toFixed(1);
  const avgTrucks = Math.round(totalTonnage / 35 / days);
  
  return { dailyData, days, cadence, efficiency, avgTrucks };
}

// --- Translation map ---
const TRADUCTION_CEREALES = {
  "Ble tendre": "wheat",
  "Ble dur": "durum wheat",
  "Mais": "corn",
  "Orge": "barley",
  "Soja": "soybean",
};

// --- Components ---

const KPICard = ({ title, value, unit, delayClass }) => (
  <div className={`card animate-fade-in ${delayClass}`}>
    <div className="kpi-title">{title}</div>
    <div className="kpi-value">
      {value}<span>{unit}</span>
    </div>
  </div>
);

const VesselTable = ({ data, searchTerm, onSearchChange, token, selectedVessel, onSelectVessel }) => {
  const getStatusClass = (efficiency) => {
    if (efficiency >= 93) return 'status-high';
    if (efficiency >= 90) return 'status-med';
    return 'status-low';
  };

  return (
    <div className="card animate-fade-in delay-2" style={{ overflow: 'hidden' }}>
      <h2 className="section-title">Active Discharge Operations</h2>
      
      {/* Search Bar */}
      <div className="search-bar-container">
        <div className="search-input-wrapper">
          <svg className="search-icon" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <path d="m21 21-4.3-4.3"></path>
          </svg>
          <input
            type="text"
            className="search-input"
            placeholder="Rechercher par nom ou cargaison..."
            value={searchTerm}
            onChange={(e) => onSearchChange(e.target.value)}
            id="vessel-search-input"
          />
          {searchTerm && (
            <button 
              className="search-clear-btn" 
              onClick={() => onSearchChange('')}
              title="Effacer la recherche"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 6 6 18"></path>
                <path d="m6 6 12 12"></path>
              </svg>
            </button>
          )}
        </div>
        {searchTerm && (
          <div className="search-results-count">
            {data.length} résultat{data.length !== 1 ? 's' : ''}
          </div>
        )}
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table className="vessel-table">
          <thead>
            <tr>
              <th>Vessel</th>
              <th>Cargo</th>
              <th>Tonnage</th>
              <th>Cadence</th>
              <th>Efficiency</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {data.map((v, i) => (
              <tr 
                key={i}
                onClick={() => onSelectVessel && onSelectVessel(v)}
                style={{
                  cursor: 'pointer',
                  backgroundColor: selectedVessel && selectedVessel.id_navire === v.id_navire ? 'rgba(59, 130, 246, 0.15)' : 'transparent',
                  transition: 'background-color 0.2s'
                }}
              >
                <td style={{ fontWeight: 500, color: '#f8fafc' }}>{v.vessel_name}</td>
                <td style={{ textTransform: 'capitalize' }}>{v.cargo_type}</td>
                <td>{v.total_tonnage.toLocaleString()} t</td>
                <td>{Math.round(v.cadence).toLocaleString()} t/d</td>
                <td>
                  <span className={`status-indicator ${getStatusClass(v.efficiency)}`}></span>
                  {v.efficiency}%
                </td>
                <td>
                  <DownloadReportButton token={token} id_navire={v.id_navire} vessel_name={v.vessel_name} />
                </td>
              </tr>
            ))}
            {data.length === 0 && (
              <tr>
                <td colSpan="6" style={{ textAlign: 'center', color: '#94a3b8' }}>
                  {searchTerm ? 'Aucun navire ne correspond à votre recherche.' : 'No active vessels found.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

const DischargeChart = ({ vessel }) => {
  if (!vessel) return null;
  // Chart the selected vessel's daily data
  const chartData = vessel.daily_data;
  
  return (
    <div className="card animate-fade-in delay-3">
      <h2 className="section-title">Discharge Rates: {vessel.vessel_name}</h2>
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

// --- Download Report Button Component ---
const DownloadReportButton = ({ token, id_navire, vessel_name }) => {
  const [isDownloading, setIsDownloading] = useState(false);

  const handleDownload = async () => {
    if (!token || isDownloading) return;

    setIsDownloading(true);
    try {
      const res = await fetch(`${API_URL}/api/rapport/telecharger/${id_navire}`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.detail || 'Erreur lors de la génération du rapport');
      }

      // Create blob and trigger download
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `dossier_${vessel_name.toLowerCase().replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.docx`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Erreur téléchargement rapport:', err);
      alert('❌ ' + err.message);
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <button
      className="icon-btn"
      onClick={handleDownload}
      disabled={isDownloading}
      title={`Télécharger le rapport pour ${vessel_name}`}
    >
      {isDownloading ? (
        <span className="download-spinner"></span>
      ) : (
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
          <polyline points="7 10 12 15 17 10"></polyline>
          <line x1="12" y1="15" x2="12" y2="3"></line>
        </svg>
      )}
    </button>
  );
};

// --- Markdown Formatter for Chat ---
const formatMessage = (text) => {
  if (!text) return null;
  return text.split('\n').map((line, i) => {
    if (!line.trim()) return <div key={i} style={{ height: '0.5rem' }}></div>;
    
    // Parse bold
    const parts = line.split(/(\*\*.*?\*\*)/g);
    const formattedLine = parts.map((part, j) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={j}>{part.substring(2, part.length - 2)}</strong>;
      }
      return part;
    });

    if (line.trim().startsWith('- ') || line.trim().startsWith('• ')) {
      return <div key={i} style={{ paddingLeft: '1rem', marginBottom: '0.3rem', display: 'flex' }}><span style={{ marginRight: '0.5rem' }}>•</span><div>{formattedLine.map((item, idx) => {
        if (typeof item === 'string') {
          if (idx === 0 && (item.startsWith('- ') || item.startsWith('• '))) {
            return <span key={idx}>{item.substring(2)}</span>;
          }
        }
        return item;
      })}</div></div>;
    }
    
    return <div key={i} style={{ marginBottom: '0.5rem' }}>{formattedLine}</div>;
  });
};

// --- IA Chat Component ---
const ChatPanel = ({ token }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'Bonjour. Je suis votre agent logistique IA. Comment puis-je vous aider avec les opérations du terminal ?' }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  // Generate a unique session ID for this browser tab
  const [sessionId] = useState(`web-session-${Date.now()}`);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, isOpen]);

  const handleSend = async () => {
    if (!input.trim() || !token) return;

    const userMessage = input.trim();
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setInput('');
    setIsLoading(true);

    try {
      const res = await fetch(`${API_URL}/api/ia/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ 
          message: userMessage,
          session_id: sessionId
        })
      });
      
      if (!res.ok) throw new Error('Erreur API IA');
      
      const data = await res.json();
      setMessages(prev => [...prev, { role: 'assistant', content: data.response }]);
    } catch (err) {
      setMessages(prev => [...prev, { role: 'assistant', content: '⚠️ Désolé, une erreur est survenue lors de la communication avec l\'IA.' }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = async () => {
    if (!token) return;
    try {
      await fetch(`${API_URL}/api/ia/reset`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` }
      });
      setMessages([{ role: 'assistant', content: 'Historique de conversation réinitialisé. Comment puis-je vous aider ?' }]);
    } catch (err) {
      console.error("Erreur reset IA", err);
    }
  };

  return (
    <>
      <button className="chat-fab" onClick={() => setIsOpen(true)}>
        <i data-lucide="message-square" className="lucide-icon"></i>
      </button>

      <div className={`chat-panel ${isOpen ? 'open' : ''}`}>
        <div className="chat-header">
          <div className="chat-title">
            <i data-lucide="bot" className="lucide-icon"></i> Agent Logistique IA
          </div>
          <div className="chat-actions">
            <button onClick={handleReset} title="Réinitialiser" className="icon-btn">
              <i data-lucide="refresh-cw" className="lucide-icon-sm"></i>
            </button>
            <button onClick={() => setIsOpen(false)} title="Fermer" className="icon-btn">
              <i data-lucide="x" className="lucide-icon-sm"></i>
            </button>
          </div>
        </div>
        
        <div className="chat-messages">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message-wrapper ${msg.role}`}>
              <div className="message-bubble">
                {formatMessage(msg.content)}
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="message-wrapper assistant">
              <div className="message-bubble typing-indicator">
                <span>.</span><span>.</span><span>.</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
        
        <div className="chat-input-area">
          <input 
            type="text" 
            placeholder="Posez une question à l'IA..." 
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            disabled={isLoading}
          />
          <button onClick={handleSend} disabled={isLoading || !input.trim()}>
            <i data-lucide="send" className="lucide-icon-sm"></i>
          </button>
        </div>
      </div>
    </>
  );
};

// --- Main App ---

// Refresh interval for polling (30 seconds)
const POLLING_INTERVAL_MS = 30000;

const App = () => {
  const [vessels, setVessels] = useState([]);
  const [token, setToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedVessel, setSelectedVessel] = useState(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const tokenRef = useRef(null);
  const selectedVesselIdRef = useRef(null);

  // Initialize lucide icons
  useEffect(() => {
    if (window.lucide) {
      window.lucide.createIcons();
    }
  });

  useEffect(() => {
    selectedVesselIdRef.current = selectedVessel ? selectedVessel.id_navire : null;
  }, [selectedVessel]);

  const authenticate = async () => {
    const formData = new URLSearchParams();
    formData.append('username', CREDENTIALS.username);
    formData.append('password', CREDENTIALS.password);

    const authRes = await fetch(`${API_URL}/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: formData
    });

    if (!authRes.ok) throw new Error('Authentification échouée');
    const authData = await authRes.json();
    return authData.access_token;
  };

  const fetchVessels = async (jwt) => {
    const authHeaders = { 'Authorization': `Bearer ${jwt}` };

    const naviresRes = await fetch(`${API_URL}/navires`, { headers: authHeaders });
    if (naviresRes.status === 401) throw new Error('EXPIRED_TOKEN');
    const naviresData = await naviresRes.json();

    const escalesRes = await fetch(`${API_URL}/escales`, { headers: authHeaders });
    if (escalesRes.status === 401) throw new Error('EXPIRED_TOKEN');
    const escalesData = await escalesRes.json();

    const escalesByNavire = {};
    escalesData.escales.forEach(e => { escalesByNavire[e.nom_navire] = e; });

    const processedVessels = [];

    for (const navire of naviresData.navires) {
      const nom = navire.nom_navire;
      const escale = escalesByNavire[nom];
      if (!escale) continue;

      const tonnage = escale.tonnage_decharge;
      const cargoType = TRADUCTION_CEREALES[navire.type_cereale] || navire.type_cereale;

      const simData = simulateDailyData(tonnage, escale.date_debut, escale.date_fin);

      processedVessels.push({
        id_navire: navire.id_navire,
        vessel_name: nom,
        cargo_type: cargoType,
        total_tonnage: tonnage,
        discharge_days: simData.days,
        cadence: simData.cadence,
        efficiency: parseFloat(simData.efficiency),
        truck_rollout: simData.avgTrucks,
        daily_data: simData.dailyData
      });
    }

    return processedVessels;
  };

  const loadData = async (isInitialLoad) => {
    try {
      if (isInitialLoad) {
        setLoading(true);
      } else {
        setIsRefreshing(true);
      }

      let jwt = tokenRef.current;
      if (!jwt) {
        jwt = await authenticate();
        tokenRef.current = jwt;
        setToken(jwt);
      }

      let processedVessels;
      try {
        processedVessels = await fetchVessels(jwt);
      } catch (err) {
        if (err.message === 'EXPIRED_TOKEN') {
          jwt = await authenticate();
          tokenRef.current = jwt;
          setToken(jwt);
          processedVessels = await fetchVessels(jwt);
        } else {
          throw err;
        }
      }

      setVessels(processedVessels);

      if (processedVessels.length > 0) {
        const stillSelected = processedVessels.find(
          v => v.id_navire === selectedVesselIdRef.current
        );
        setSelectedVessel(stillSelected || processedVessels[0]);
      } else {
        setSelectedVessel(null);
      }

      setLastUpdated(new Date());
      setError(null);
    } catch (err) {
      console.error("Erreur de chargement des données", err);
      if (isInitialLoad) {
        setError(err.message);
      }
    } finally {
      if (isInitialLoad) {
        setLoading(false);
      } else {
        setIsRefreshing(false);
      }
    }
  };

  useEffect(() => {
    loadData(true);

    const intervalId = setInterval(() => {
      loadData(false);
    }, POLLING_INTERVAL_MS);

    return () => clearInterval(intervalId);
  }, []);

  // Filter vessels based on search term
  const filteredVessels = vessels.filter(v => {
    if (!searchTerm.trim()) return true;
    const term = searchTerm.toLowerCase();
    return (
      v.vessel_name.toLowerCase().includes(term) ||
      v.cargo_type.toLowerCase().includes(term)
    );
  });

  if (loading) {
    return (
      <div className="dashboard-container flex-center">
        <div className="spinner"></div>
        <p style={{ marginTop: '1rem', color: 'var(--text-secondary)' }}>Loading terminal data...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="dashboard-container flex-center">
        <div className="card" style={{ borderColor: '#ef4444' }}>
          <h2 style={{ color: '#ef4444' }}>⚠️ Connection Error</h2>
          <p style={{ marginTop: '1rem', color: 'var(--text-secondary)' }}>Failed to load data: {error}</p>
          <p style={{ marginTop: '0.5rem', fontSize: '0.9rem' }}>Make sure the FastAPI server is running on port 8000.</p>
        </div>
      </div>
    );
  }

  // Calculate fleet aggregates
  const fleetCadence = vessels.length ? (vessels.reduce((acc, v) => acc + v.cadence, 0) / vessels.length).toFixed(1) : 0;
  const fleetEfficiency = vessels.length ? (vessels.reduce((acc, v) => acc + v.efficiency, 0) / vessels.length).toFixed(1) : 0;
  const activeVessels = vessels.length;

  return (
    <div className="dashboard-container">
     <header>
        <h1>Cereal Terminal Analytics</h1>
        <div className="header-actions">
          <div className="badge" title="Rafraîchissement automatique toutes les 30 secondes">
            <span
              style={{
                display: 'inline-block',
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                backgroundColor: '#22c55e',
                marginRight: '6px',
                animation: isRefreshing ? 'pulse 1s infinite' : 'none'
              }}
            ></span>
            {isRefreshing
              ? 'Mise à jour...'
              : lastUpdated
                ? `Auto-refresh (30s) · ${lastUpdated.toLocaleTimeString()}`
                : 'Live Operations'}
          </div>
        </div>
      </header>

      <div className="kpi-grid">
        <KPICard title="Active Vessels" value={activeVessels} unit="ships" delayClass="delay-1" />
        <KPICard title="Fleet Mean Cadence" value={Number(fleetCadence).toLocaleString()} unit="t/day" delayClass="delay-2" />
        <KPICard title="Fleet Efficiency" value={fleetEfficiency} unit="%" delayClass="delay-3" />
      </div>

      <div className="content-grid">
        <VesselTable 
          data={filteredVessels} 
          searchTerm={searchTerm} 
          onSearchChange={setSearchTerm} 
          token={token}
          selectedVessel={selectedVessel}
          onSelectVessel={setSelectedVessel}
        />
        <DischargeChart vessel={selectedVessel} />
      </div>

      {token && <ChatPanel token={token} />}
    </div>
  );
};

// Render
const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
