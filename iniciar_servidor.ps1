# iniciar_servidor.ps1
# Inicia o servidor do Centro de Línguas se ainda não estiver rodando.
# Executado automaticamente pelo Windows no login do usuário.

$portaOcupada = Get-NetTCPConnection -LocalPort 8501 -ErrorAction SilentlyContinue
if ($portaOcupada) {
    exit 0  # já está rodando, nada a fazer
}

$python = "C:\Users\clufc\AppData\Local\Programs\Python\Python312\python.exe"
$diretorio = "C:\Users\clufc\Desktop\centro_de_linguas"

Start-Process `
    -FilePath $python `
    -ArgumentList "-m streamlit run main.py --server.headless true" `
    -WorkingDirectory $diretorio `
    -WindowStyle Hidden
