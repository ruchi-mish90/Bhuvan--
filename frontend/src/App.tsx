import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Landing from './pages/Landing';
import Dashboard from './pages/Dashboard';
import DigitalTwin from './pages/DigitalTwin';
import ClimateMonitor from './pages/ClimateMonitor';
import DistrictClimateHealth from './pages/DistrictClimateHealth';
import DisasterPrediction from './pages/DisasterPrediction';
import SatelliteExplorer from './pages/SatelliteExplorer';
import SimulationLab from './pages/SimulationLab';
import AiAssistant from './pages/AiAssistant';
import Reports from './pages/Reports';
import Settings from './pages/Settings';
import Auth from './pages/Auth';
import ErrorBoundary from './components/ui/ErrorBoundary';

const queryClient = new QueryClient();

export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/auth" element={<Auth />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/digital-twin" element={<DigitalTwin />} />
            <Route path="/climate-monitor" element={<ClimateMonitor />} />
            <Route path="/district-health" element={<DistrictClimateHealth />} />
            <Route path="/disaster-prediction" element={<DisasterPrediction />} />
            <Route path="/satellite-explorer" element={<SatelliteExplorer />} />
            <Route path="/simulation-lab" element={<SimulationLab />} />
            <Route path="/ai-assistant" element={<AiAssistant />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
