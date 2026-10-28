import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { Brain, History, Activity, AlertCircle, Upload, RefreshCw } from 'lucide-react';
import './App.css';
import { predictTarget, evaluateModel } from './services/api';

// ==========================================
// CONFIGURATION DE VOS VARIABLES ML (X)
// ==========================================
const FEATURES_CONFIG = [
  { id: 'product_id', label: 'ID du Produit', type: 'text', default: 'PRD-1024' },
  { id: 'day_of_week', label: 'Jour de la semaine (1-7)', type: 'number', default: 3 },
  { id: 'week_number', label: 'Numéro de semaine', type: 'number', default: 42 },
  { id: 'sales_prev_day', label: 'Ventes jour précédent', type: 'number', default: 45 },
  { id: 'sales_7_days_ago', label: 'Ventes il y a 7 jours', type: 'number', default: 40 },
  { id: 'avg_sales_7_days', label: 'Moyenne ventes (7j)', type: 'number', default: 42.5 },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('tester');
  const [history, setHistory] = useState([]); 

  return (
    <div className="app-container">
      {/* BARRE LATÉRALE */}
      <div className="sidebar">
        <div className="sidebar-header">
          <Brain size={32} /> StockWise AI
        </div>
        <nav className="sidebar-nav">
          <button className={`sidebar-btn ${activeTab === 'tester' ? 'active' : ''}`} onClick={() => setActiveTab('tester')}>
            <Brain size={20} /> Tester mon Modèle
          </button>
          <button className={`sidebar-btn ${activeTab === 'evaluation' ? 'active' : ''}`} onClick={() => setActiveTab('evaluation')}>
            <Activity size={20} /> Évaluation (CSV)
          </button>
          <button className={`sidebar-btn ${activeTab === 'history' ? 'active' : ''}`} onClick={() => setActiveTab('history')}>
            <History size={20} /> Historique
          </button>
        </nav>
      </div>

      {/* CONTENU PRINCIPAL */}
      <div className="main-content">
        {activeTab === 'tester' && <ModelTester history={history} setHistory={setHistory} />}
        {activeTab === 'evaluation' && <ModelEvaluator />}
        {activeTab === 'history' && <PredictionHistory history={history} />}
      </div>
    </div>
  );
}

// ==========================================
// 1. PAGE DE TEST DU MODÈLE
// ==========================================
function ModelTester({ history, setHistory }) {
  const [inputs, setInputs] = useState(
    FEATURES_CONFIG.reduce((acc, feature) => ({ ...acc, [feature.id]: feature.default }), {})
  );
  const [actualY, setActualY] = useState('');
  
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const handleInputChange = (id, value, type) => {
    setInputs(prev => ({ ...prev, [id]: type === 'number' ? Number(value) : value }));
  };

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true); setError(null); setResult(null);

    try {
      const response = await predictTarget(inputs);
      const predictedY = response.prediction; 
      
      setResult({ predictedY, inputsUsed: inputs });
      
      setHistory(prev => [{
        date: new Date().toLocaleString(),
        inputs,
        predictedY,
        actualY: actualY !== '' ? Number(actualY) : null
      }, ...prev]);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setInputs(FEATURES_CONFIG.reduce((acc, feature) => ({ ...acc, [feature.id]: feature.default }), {}));
    setActualY('');
    setResult(null);
    setError(null);
  };

  return (
    <div>
      <h1 className="page-title">Tester mon Modèle Machine Learning</h1>
      
      {error && (
        <div className="alert-error">
          <AlertCircle size={20} /> {error}
        </div>
      )}

      <div className="grid-2">
        {/* FORMULAIRE (X) */}
        <div className="card">
          <h2 className="card-title">Variables d'entrée (Features X)</h2>
          <form onSubmit={handlePredict}>
            {FEATURES_CONFIG.map(feature => (
              <div key={feature.id} className="form-group">
                <label className="form-label">{feature.label}</label>
                <input
                  type={feature.type}
                  step="any"
                  required
                  value={inputs[feature.id]}
                  onChange={(e) => handleInputChange(feature.id, e.target.value, feature.type)}
                  className="form-input"
                />
              </div>
            ))}
            
            <div className="form-group" style={{ marginTop: '1.5rem', paddingTop: '1rem', borderTop: '1px solid var(--border)' }}>
              <label className="form-label" style={{ color: '#15803d' }}>Y Réel (Optionnel - pour calculer l'erreur)</label>
              <input
                type="number"
                step="any"
                value={actualY}
                onChange={(e) => setActualY(e.target.value)}
                placeholder="Laissez vide si inconnu"
                className="form-input"
                style={{ backgroundColor: '#f0fdf4', borderColor: '#bbf7d0' }}
              />
            </div>

            <div className="btn-group">
              <button type="submit" disabled={loading} className="btn btn-primary">
                {loading ? <RefreshCw className="spin" size={20} /> : 'Prédire (Y)'}
              </button>
              <button type="button" onClick={handleReset} className="btn btn-secondary">
                Réinitialiser
              </button>
            </div>
          </form>
        </div>

        {/* RESULTATS */}
        <div className="card">
          <h2 className="card-title">Résultat de la Prédiction</h2>
          {result ? (
            <div>
              <div className="result-box">
                <p style={{ margin: '0 0 0.5rem 0', fontWeight: 'bold', color: '#3b82f6', textTransform: 'uppercase' }}>Quantité Prédite (Y)</p>
                <p className="result-value">{result.predictedY.toFixed(2)}</p>
              </div>

              {actualY !== '' && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                  <div style={{ padding: '1rem', backgroundColor: '#f8fafc', border: '1px solid var(--border)', borderRadius: '0.5rem' }}>
                    <p style={{ fontSize: '0.8rem', color: '#64748b', margin: '0 0 0.5rem 0' }}>Y RÉEL</p>
                    <p style={{ fontSize: '1.25rem', fontWeight: 'bold', margin: 0 }}>{Number(actualY).toFixed(2)}</p>
                  </div>
                  <div style={{ padding: '1rem', backgroundColor: '#fff7ed', border: '1px solid #ffedd5', borderRadius: '0.5rem' }}>
                    <p style={{ fontSize: '0.8rem', color: '#c2410c', margin: '0 0 0.5rem 0' }}>ERREUR ABSOLUE</p>
                    <p style={{ fontSize: '1.25rem', fontWeight: 'bold', color: '#c2410c', margin: 0 }}>
                      {Math.abs(Number(actualY) - result.predictedY).toFixed(2)}
                    </p>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div style={{ textAlign: 'center', color: '#94a3b8', padding: '4rem 0' }}>
              <Brain size={64} style={{ opacity: 0.2, marginBottom: '1rem' }} />
              <p>Entrez les variables et cliquez sur Prédire.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ==========================================
// 2. PAGE D'ÉVALUATION (CSV)
// ==========================================
function ModelEvaluator() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [evalData, setEvalData] = useState(null);

  const handleEvaluate = async (e) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true); setError(null); setEvalData(null);
    try {
      const data = await evaluateModel(file);
      setEvalData(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h1 className="page-title">Évaluation Globale (Test Set)</h1>
      
      <div className="card">
        <form onSubmit={handleEvaluate} style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end' }}>
          <div className="form-group" style={{ flex: 1, marginBottom: 0 }}>
            <label className="form-label">Importer le dataset de test (CSV)</label>
            <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files[0])} className="form-input" required />
          </div>
          <button type="submit" disabled={loading || !file} className="btn btn-primary" style={{ flex: 'none' }}>
            {loading ? <RefreshCw className="spin" size={20} /> : <><Upload size={20} /> Évaluer le modèle</>}
          </button>
        </form>
        {error && <p style={{ color: 'red', marginTop: '1rem' }}>{error}</p>}
      </div>

      {evalData && (
        <>
          <div className="grid-3" style={{ marginTop: '2rem', marginBottom: '2rem' }}>
            <div className="card metric-card">
              <p className="form-label">MAE</p>
              <p className="metric-value">{Number(evalData.metrics.mae).toFixed(4)}</p>
            </div>
            <div className="card metric-card">
              <p className="form-label">RMSE</p>
              <p className="metric-value">{Number(evalData.metrics.rmse).toFixed(4)}</p>
            </div>
            <div className="card metric-card">
              <p className="form-label">R² SCORE</p>
              <p className="metric-value" style={{ color: '#059669' }}>{Number(evalData.metrics.r2).toFixed(4)}</p>
            </div>
          </div>

          <div className="card">
            <h3 className="card-title">Y Réel vs Y Prédit (Graphique)</h3>
            <div style={{ height: '300px' }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={evalData.predictions.slice(0, 50)}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="id" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="actual" stroke="#10b981" name="Y Réel" strokeWidth={2} />
                  <Line type="monotone" dataKey="predicted" stroke="#3b82f6" name="Y Prédit" strokeWidth={2} strokeDasharray="5 5" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

// ==========================================
// 3. PAGE HISTORIQUE
// ==========================================
function PredictionHistory({ history }) {
  return (
    <div>
      <h1 className="page-title">Historique des Prédictions</h1>
      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        {history.length === 0 ? (
          <p style={{ padding: '3rem', textAlign: 'center', color: '#64748b' }}>Aucune prédiction pour l'instant.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Y Prédit</th>
                <th>Y Réel</th>
                <th>Erreur Absolue</th>
              </tr>
            </thead>
            <tbody>
              {history.map((item, idx) => (
                <tr key={idx}>
                  <td style={{ color: '#64748b', fontSize: '0.9rem' }}>{item.date}</td>
                  <td style={{ fontWeight: 'bold', color: '#2563eb' }}>{item.predictedY.toFixed(2)}</td>
                  <td>{item.actualY !== null ? item.actualY.toFixed(2) : '-'}</td>
                  <td style={{ color: '#c2410c' }}>
                    {item.actualY !== null ? Math.abs(item.actualY - item.predictedY).toFixed(2) : '-'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}