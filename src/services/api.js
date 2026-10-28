import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const predictTarget = async (features) => {
  try {
    const response = await axios.post(`${API_URL}/predict`, features);
    return response.data;
  } catch (error) {
    if (error.response) throw new Error(error.response.data.detail || "Échec de la prédiction du modèle.");
    throw new Error("Le backend est injoignable. Vérifiez que FastAPI est lancé.");
  }
};

export const evaluateModel = async (csvFile) => {
  try {
    const formData = new FormData();
    formData.append('file', csvFile);
    
    const response = await axios.post(`${API_URL}/evaluate`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
  } catch (error) {
    if (error.response) throw new Error(error.response.data.detail || "Échec de l'évaluation du modèle.");
    throw new Error("Le backend est injoignable. Vérifiez que FastAPI est lancé.");
  }
};