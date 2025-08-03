import React, { useState } from 'react';
import { useKeycloak } from '@react-keycloak/web';

const ReportPage: React.FC = () => {
  const { keycloak, initialized } = useKeycloak();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const downloadReport = async () => {
    if (!keycloak?.token) {
      setError('Not authenticated');
      return;
    }

    try {
      setLoading(true);
      setError(null);

      const response = await fetch(`${process.env.REACT_APP_API_URL}/reports`, {
        headers: {
          'Authorization': `Bearer ${keycloak.token}`
        }
      });      
     
 if (!response.ok) {
      // Обработка ошибок, если запрос не удался (напр. 401 Unauthorized)
      throw new Error(`Ошибка: Код: ${response.status}, Текст: ${response.statusText}`);
    }

    // 1. Получаем заголовок 'Content-Disposition' из ответа
    const disposition = response.headers.get('Content-Disposition');
    
    let filename = "default-report.json"; // Имя по умолчанию, если заголовок не найден

    // 2. Извлекаем имя файла из заголовка с помощью регулярного выражения
    if (disposition && disposition.includes('attachment')) {
      const filenameRegex = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/;
      const matches = filenameRegex.exec(disposition);
      if (matches != null && matches[1]) {
        // Убираем кавычки и лишние пробелы
        filename = matches[1].replace(/['"]/g, '').trim();
      }
    }

    // 3. Получаем тело ответа как Blob (двоичные данные)
    const blob = await response.blob();

    // 4. Создаем временную ссылку для скачивания файла
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.style.display = 'none'; // Ссылка не будет видна на странице
    a.href = url;
    
    // 5. Устанавливаем имя файла, полученное с бэкенда!
    a.download = filename; 
    
    document.body.appendChild(a);
    a.click(); // Имитируем клик для начала скачивания

    // 6. Очищаем за собой
    window.URL.revokeObjectURL(url);
    a.remove();

      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  if (!initialized) {
    return <div>Loading...</div>;
  }

  if (!keycloak.authenticated) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
        <button
          onClick={() => keycloak.login()}
          className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
        >
          Login
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
      <div className="p-8 bg-white rounded-lg shadow-md">
        <h1 className="text-2xl font-bold mb-6">Usage Reports</h1>
        
        <button
          onClick={downloadReport}
          disabled={loading}
          className={`px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 ${
            loading ? 'opacity-50 cursor-not-allowed' : ''
          }`}
        >
          {loading ? 'Generating Report...' : 'Download Report'}
        </button>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded">
            {error}
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportPage;