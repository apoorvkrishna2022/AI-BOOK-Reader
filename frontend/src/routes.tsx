// Route definitions per ARCHITECTURE.md §10.2
// / → redirect to /library (if authed) or /login
// /login → LoginPage
// /register → RegisterPage
// /library → LibraryPage (protected)
// /books/:bookId → BookPage (protected)
// /modules/:moduleId → ModulePage (protected)

import { createBrowserRouter, Navigate } from 'react-router-dom';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { LibraryPage } from './pages/LibraryPage';
import { BookPage } from './pages/BookPage';
import { ModulePage } from './pages/ModulePage';
import { StructureReviewPage } from './pages/StructureReviewPage';
import { ProtectedRoute } from './auth/ProtectedRoute';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Navigate to="/library" replace />,
  },
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    path: '/register',
    element: <RegisterPage />,
  },
  {
    // Protected routes — all require authentication
    element: <ProtectedRoute />,
    children: [
      {
        path: '/library',
        element: <LibraryPage />,
      },
      {
        path: '/books/:bookId',
        element: <BookPage />,
      },
      {
        path: '/modules/:moduleId',
        element: <ModulePage />,
      },
      {
        path: '/books/:bookId/review',
        element: <StructureReviewPage />,
      },
    ],
  },
]);
