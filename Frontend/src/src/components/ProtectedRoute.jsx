import { Navigate, Outlet } from 'react-router-dom';

const ProtectedRoute = () => {
  const token = localStorage.getItem('token');

  // Если токена нет, перенаправляем на страницу входа
  if (!token) {
    return <Navigate to="/login" replace />;
  }

  // Если токен есть, рендерим вложенный маршрут (ProfilePage)
  return <Outlet />;
};

export default ProtectedRoute;