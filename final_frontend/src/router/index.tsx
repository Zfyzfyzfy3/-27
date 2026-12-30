import { createBrowserRouter, Navigate } from 'react-router-dom';

import MainLayout from '../layouts/MainLayout';
import PresalePage from '../pages/Presale';
import AftersalePage from '../pages/Aftersale';
import RepairPage from '../pages/Repair';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <MainLayout />,
    children: [
      { index: true, element: <Navigate to="/presale" replace /> },
      { path: 'presale', element: <PresalePage /> },
      { path: 'aftersale', element: <AftersalePage /> },
      { path: 'repair', element: <RepairPage /> },
    ],
  },
]);
