// Books API — GET /books, POST /books, GET /books/{book_id}/modules, structure + process
import apiClient from './client';
import type {
  Book,
  BookListItem,
  BookStructure,
  StructureChapter,
  UploadBookResponse,
} from '../types/book';

export async function listBooks(): Promise<BookListItem[]> {
  const response = await apiClient.get<{ books: BookListItem[] }>('/books');
  return (response.data as { books: BookListItem[] }).books;
}

export async function uploadBook(file: File): Promise<UploadBookResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<UploadBookResponse>('/books', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data as UploadBookResponse;
}

export async function getBookModules(bookId: string): Promise<Book> {
  const response = await apiClient.get<Book>(`/books/${bookId}/modules`);
  return response.data as Book;
}

export async function renameBook(bookId: string, title: string): Promise<void> {
  await apiClient.patch(`/books/${bookId}`, { title });
}

export async function deleteBook(bookId: string): Promise<void> {
  await apiClient.delete(`/books/${bookId}`);
}

export async function getBookStructure(bookId: string): Promise<BookStructure> {
  const response = await apiClient.get<BookStructure>(`/books/${bookId}/structure`);
  return response.data as BookStructure;
}

export async function updateBookStructure(
  bookId: string,
  chapters: StructureChapter[],
): Promise<{ saved: boolean; error?: string }> {
  const response = await apiClient.put<{ saved: boolean; error?: string }>(
    `/books/${bookId}/structure`,
    { chapters },
  );
  return response.data as { saved: boolean; error?: string };
}

export async function processBook(bookId: string): Promise<void> {
  await apiClient.post(`/books/${bookId}/process`);
}
