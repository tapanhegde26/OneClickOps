import React, { useState, useEffect } from 'react';

const API_URL = 'http://localhost:8022/api/v1';

function App() {
  const [tab, setTab] = useState('create');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [infrastructures, setInfrastructures] = useState([]);
  const [tasks, setTasks] = useState({});
  const [costEstimate, setCostEstimate] = useState(null);
  
  const [form, setForm] = useState({
    cloud_provider: 'aws',
    customer_name: '',
    environment_name: '',
    environment_type: 'dev',
    environment_size: 'small',
  });

  useEffect(() => {
    if (tab === 'list') fetchInfrastructures();
  }, [tab]);

  useEffect(() => {
    if (form.cloud_provider && form.environment_size) {
      estimateCost();
    }
  }, [form.cloud_provider, form.environment_size]);

  const fetchInfrastructures = async () => {
    try {
      const res = await fetch(`${API_URL}/infrastructure`);
      const data = await res.json();
      setInfrastructures(data.items || []);
    } catch (e) {
      console.error('Failed to fetch:', e);
    }
  };

  const estimateCost = async () => {
    try {
      const res = await fetch(`${API_URL}/catalog/cost-estimate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cloud_provider: form.cloud_provider,
          environment_size: form.environment_size,
        }),
      });
      const data = await res.json();
      setCostEstimate(data);
    } catch (e) {
      console.error('Cost estimate failed:', e);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.customer_name || !form.environment_name) {
      setMessage({ type: 'error', text: 'Please fill in all required fields' });
      return;
    }
    
    setLoading(true);
    setMessage(null);
    
    try {
      const res = await fetch(`${API_URL}/infrastructure`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      const data = await res.json();
      
      if (res.ok) {
        setMessage({ type: 'success', text: `Infrastructure creation started! Task ID: ${data.task_id}` });
        setTasks(prev => ({ ...prev, [data.task_id]: { status: 'queued', progress: 0 } }));
        pollTask(data.task_id);
        setForm({ ...form, customer_name: '', environment_name: '' });
      } else {
        setMessage({ type: 'error', text: data.detail || 'Failed to create infrastructure' });
      }
    } catch (e) {
      setMessage({ type: 'error', text: 'Network error. Please try again.' });
    }
    setLoading(false);
  };

  const pollTask = async (taskId) => {
    const poll = async () => {
      try {
        const res = await fetch(`${API_URL}/tasks/${taskId}`);
        const data = await res.json();
        setTasks(prev => ({ ...prev, [taskId]: data }));
        
        if (data.status !== 'SUCCESS' && data.status !== 'FAILURE') {
          setTimeout(poll, 3000);
        }
      } catch (e) {
        console.error('Poll failed:', e);
      }
    };
    poll();
  };

  const providers = [
    { id: 'aws', name: 'Amazon AWS', icon: '☁️', desc: 'EKS + RDS' },
    { id: 'azure', name: 'Microsoft Azure', icon: '🔷', desc: 'AKS + PostgreSQL' },
    { id: 'gcp', name: 'Google Cloud', icon: '🌐', desc: 'GKE + Cloud SQL' },
  ];

  return (
    <div className="container">
      <div className="header">
        <h1>🚀 OneClickOps</h1>
        <p>Self-Service Infrastructure Provisioning</p>
      </div>

      <div className="tabs">
        <button className={`tab ${tab === 'create' ? 'active' : ''}`} onClick={() => setTab('create')}>
          Create Environment
        </button>
        <button className={`tab ${tab === 'list' ? 'active' : ''}`} onClick={() => setTab('list')}>
          My Environments
        </button>
        <button className={`tab ${tab === 'tasks' ? 'active' : ''}`} onClick={() => setTab('tasks')}>
          Tasks ({Object.keys(tasks).length})
        </button>
      </div>

      {message && (
        <div className={`alert alert-${message.type}`}>{message.text}</div>
      )}

      {tab === 'create' && (
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '20px' }}>
          <div className="card">
            <h2>Create New Environment</h2>
            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label>Cloud Provider</label>
                <div className="provider-cards">
                  {providers.map(p => (
                    <div
                      key={p.id}
                      className={`provider-card ${form.cloud_provider === p.id ? 'selected' : ''}`}
                      onClick={() => setForm({ ...form, cloud_provider: p.id })}
                    >
                      <div className="icon">{p.icon}</div>
                      <div className="name">{p.name}</div>
                      <div style={{ fontSize: '12px', color: '#666' }}>{p.desc}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Customer Name *</label>
                  <input
                    type="text"
                    placeholder="e.g., acme-corp"
                    value={form.customer_name}
                    onChange={e => setForm({ ...form, customer_name: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') })}
                  />
                </div>
                <div className="form-group">
                  <label>Environment Name *</label>
                  <input
                    type="text"
                    placeholder="e.g., dev, staging"
                    value={form.environment_name}
                    onChange={e => setForm({ ...form, environment_name: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') })}
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Environment Type</label>
                  <select value={form.environment_type} onChange={e => setForm({ ...form, environment_type: e.target.value })}>
                    <option value="dev">Development</option>
                    <option value="qa">QA Testing</option>
                    <option value="stage">Staging</option>
                    <option value="uat">UAT</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Environment Size</label>
                  <select value={form.environment_size} onChange={e => setForm({ ...form, environment_size: e.target.value })}>
                    <option value="small">Small (3 nodes)</option>
                    <option value="medium">Medium (5 nodes)</option>
                    <option value="large">Large (8 nodes)</option>
                  </select>
                </div>
              </div>

              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading && <span className="loading"></span>}
                {loading ? 'Creating...' : 'Create Environment'}
              </button>
            </form>
          </div>

          <div>
            <div className="cost-card">
              <div className="label">Estimated Monthly Cost</div>
              <div className="amount">${costEstimate?.total || '---'}</div>
              <div className="label">{form.cloud_provider.toUpperCase()} • {form.environment_size}</div>
            </div>
            
            {costEstimate?.resources && (
              <div className="card" style={{ marginTop: '20px' }}>
                <h2>Cost Breakdown</h2>
                {costEstimate.resources.map((r, i) => (
                  <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid #eee' }}>
                    <span>{r.name || r.type}</span>
                    <span style={{ fontWeight: '600' }}>${r.total_cost}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'list' && (
        <div className="card">
          <h2>My Environments</h2>
          {infrastructures.length === 0 ? (
            <p style={{ color: '#666', textAlign: 'center', padding: '40px' }}>No environments yet. Create your first one!</p>
          ) : (
            <div className="infra-list">
              {infrastructures.map(infra => (
                <div key={infra.id} className="infra-item">
                  <div>
                    <strong>{infra.customer_name}-{infra.environment_name}</strong>
                    <div style={{ fontSize: '14px', color: '#666' }}>
                      {infra.cloud_provider?.toUpperCase()} • {infra.environment_type} • {infra.environment_size}
                    </div>
                  </div>
                  <span className={`status-badge status-${infra.status}`}>{infra.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'tasks' && (
        <div className="card">
          <h2>Active Tasks</h2>
          {Object.keys(tasks).length === 0 ? (
            <p style={{ color: '#666', textAlign: 'center', padding: '40px' }}>No active tasks</p>
          ) : (
            Object.entries(tasks).map(([id, task]) => (
              <div key={id} style={{ padding: '15px', border: '1px solid #e0e0e0', borderRadius: '8px', marginBottom: '10px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '10px' }}>
                  <strong>Task: {id.slice(0, 8)}...</strong>
                  <span className={`status-badge status-${task.status?.toLowerCase()}`}>{task.status}</span>
                </div>
                <div className="progress-bar">
                  <div className="progress-fill" style={{ width: `${task.progress || 0}%` }}></div>
                </div>
                <div style={{ fontSize: '14px', color: '#666' }}>{task.current_step || 'Waiting...'}</div>
              </div>
            ))
          )}
        </div>
      )}

      <div style={{ textAlign: 'center', marginTop: '40px', color: '#999', fontSize: '14px' }}>
        OneClickOps v2.0 • Multi-Cloud Infrastructure Provisioning
      </div>
    </div>
  );
}

export default App;
