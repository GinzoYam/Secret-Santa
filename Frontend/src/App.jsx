import { Routes, Route } from 'react-router-dom';
import LandingPage from './pages/LandingPage'; // <-- Добавили импорт лендинга
import HomePage from './pages/HomePage';
import RoomPage from './pages/RoomPage';
import SuperAdmin from './pages/SuperAdmin';

function App() {
  return (
    <div className="app-wrapper">
      <main className="app-main">
        <Routes>
          {/* Главная страница теперь Лендинг */}
          <Route path="/" element={<LandingPage />} />
          
          {/* Создание комнаты переехало на отдельный путь */}
          <Route path="/create-room" element={<HomePage />} />
          
          {/* Остальные маршруты */}
          <Route path="/room/:id" element={<RoomPage />} />
          <Route path="/superadmin" element={<SuperAdmin />} />
        </Routes>
      </main>
    </div>
  );
}

export default App;
