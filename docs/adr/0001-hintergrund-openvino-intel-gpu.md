# Hintergrund-Entfernung über ONNX + OpenVINO auf Intel-GPU

Der Server ist ein Ubuntu-Host mit Intel-GPU, nicht NVIDIA. Deshalb läuft die Freistellung (rembg-Modelle als ONNX) über onnxruntime mit dem OpenVINO Execution Provider. Der Container bekommt dafür `/dev/dri`. Fehlt die GPU oder schlägt OpenVINO fehl, nutzt die App ohne Abbruch den CPU-Provider. CUDA-Pakete (onnxruntime-gpu, PyTorch-CUDA) werden bewusst nicht verwendet.

## Consequences

Die iGPU ist eine Intel UHD der 10. Generation (Gen9.5). Neuere Intel-Compute-Runtime-Versionen unterstützen sie nur noch im „legacy“-Zweig. Das Image muss diesen Zweig enthalten, und die OpenVINO-Version muss dazu passen. Große Modelle wie BiRefNet laufen darauf nur mäßig schnell. Die Wahl des Modells ist deshalb eine Abwägung zwischen Geschwindigkeit und Qualität.

Gemessen auf york (UHD 630, Dezember 2026): Das OpenVINO-GPU-Plugin erkennt die iGPU, kann BiRefNet-portrait aber nicht übersetzen (kein Kernel für ein 5D-GatherND, auch nicht mit FP32). Die Freistellung läuft dort also auf der CPU: rund 50 s pro Foto. Die CPU-Session läuft ohne Speicher-Arena, denn mit Arena braucht sie über 20 GB RAM, ohne rund 7,5 GB bei gleicher Zeit. `/api/health` meldet das Gerät, auf dem das geladene Modell wirklich läuft.
