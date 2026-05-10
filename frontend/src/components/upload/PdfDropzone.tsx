// Drag-and-drop + click-to-browse PDF upload component.
// Accepts application/pdf only. Shows loading state during upload.

import { useState, useRef, useCallback } from 'react';
import type { DragEvent, ChangeEvent } from 'react';
import { uploadBook } from '../../api/books';
import { extractErrorMessage } from '../../lib/envelope';

interface PdfDropzoneProps {
  onSuccess: (bookId: string) => void;
}

export function PdfDropzone({ onSuccess }: PdfDropzoneProps) {
  const [isDragOver, setIsDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const validateFile = useCallback((file: File): string | null => {
    if (file.type !== 'application/pdf' && !file.name.endsWith('.pdf')) {
      return 'Only PDF files are accepted.';
    }
    return null;
  }, []);

  const handleFileSelected = useCallback((file: File) => {
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      setSelectedFile(null);
      return;
    }
    setError(null);
    setSelectedFile(file);
  }, [validateFile]);

  const handleDragOver = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOver(true);
  }, []);

  const handleDragLeave = useCallback(() => {
    setIsDragOver(false);
  }, []);

  const handleDrop = useCallback(
    (e: DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      setIsDragOver(false);
      const file = e.dataTransfer.files[0];
      if (file) handleFileSelected(file);
    },
    [handleFileSelected],
  );

  const handleInputChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) handleFileSelected(file);
    },
    [handleFileSelected],
  );

  const handleUpload = useCallback(async () => {
    if (!selectedFile || isUploading) return;

    setIsUploading(true);
    setError(null);

    try {
      const result = await uploadBook(selectedFile);
      onSuccess(result.book_id);
    } catch (err) {
      setError(extractErrorMessage(err, 'Upload failed. Please try again.'));
    } finally {
      setIsUploading(false);
    }
  }, [selectedFile, isUploading, onSuccess]);

  const zoneClasses = [
    'flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-12 text-center transition-colors cursor-pointer',
    isDragOver ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-blue-400 hover:bg-gray-50',
  ].join(' ');

  return (
    <div className="flex flex-col gap-4">
      <div
        className={zoneClasses}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        aria-label="Upload PDF — click or drag and drop"
        tabIndex={0}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          onChange={handleInputChange}
          aria-hidden="true"
        />
        <div className="text-4xl text-gray-400">📄</div>
        <div>
          <p className="text-base font-medium text-gray-700">
            Drop your PDF here or <span className="text-blue-600 underline">browse</span>
          </p>
          <p className="mt-1 text-sm text-gray-400">Digital PDFs with a table of contents only</p>
        </div>
        {selectedFile && (
          <p className="text-sm font-medium text-green-700 bg-green-50 rounded px-3 py-1">
            {selectedFile.name}
          </p>
        )}
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}

      {selectedFile && (
        <button
          onClick={handleUpload}
          disabled={isUploading}
          className="self-end rounded-lg bg-blue-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isUploading ? 'Uploading...' : 'Upload PDF'}
        </button>
      )}
    </div>
  );
}
