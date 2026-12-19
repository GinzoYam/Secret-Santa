import { Routes, Route } from 'react-router-dom';
import LandingPage from './pages/LandingPage';
import HomePage from './pages/HomePage';
import RoomPage from './pages/RoomPage';
import SuperAdmin from './pages/SuperAdmin';
import ProfilePage from './pages/ProfilePage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage'; // <-- Импорт
import ProtectedRoute from './components/ProtectedRoute';
import RoomJoinPage from './pages/RoomJoinPage';

function App() {
  return (
    <div className="app-wrapper">
      <main className="app-main">
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/create-room" element={<HomePage />} />
          
          <Route element={<ProtectedRoute />}>
            <Route path="/profile" element={<ProfilePage />} />
          </Route>
          
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} /> {/* <-- Заменили заглушку */}

          <Route path="/room/:id" element={<RoomPage />} />
          <Route path="/superadmin" element={<SuperAdmin />} />
          <Route path="/room/join" element={<RoomJoinPage />} />
        </Routes>
      </main>
    </div>
  );
}

export default App;