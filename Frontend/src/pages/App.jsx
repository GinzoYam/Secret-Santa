import { Routes, Route } from 'react-router-dom';
import LandingPage from './pages/LandingPage'; // <-- Импорт новой страницы
import HomePage from './pages/HomePage';
import RoomPage from './pages/RoomPage';
import SuperAdmin from './pages/SuperAdmin';

function App() {
  return (
    <div className="app-wrapper">
      <main className="app-main">
        <Routes>
          {/* Лендинг - главная страница */}
          <Route path="/" element={<LandingPage />} />
          
          {/* Создание комнаты - отдельная страница */}
          <Route path="/create-room" element={<HomePage />} />
          
          <Route path="/room/:id" element={<RoomPage />} />
          <Route path="/superadmin" element={<SuperAdmin />} />
        </Routes>
      </main>
    </div>
  );
}

export default App;