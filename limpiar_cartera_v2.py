"""
Script de limpieza de cartera - Versión 2
Detecta y fusiona posiciones duplicadas del mismo ticker.
"""
import json
import shutil
from datetime import datetime

ARCHIVO = "cartera_juan.json"

def main():
    print("=" * 60)
    print("🔧 LIMPIEZA DE CARTERA - Versión 2")
    print("=" * 60)
    
    # 1. Cargar datos
    try:
        with open(ARCHIVO, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except Exception as e:
        print(f"❌ Error al cargar {ARCHIVO}: {e}")
        return
    
    cartera = datos.get("cartera", [])
    print(f"\n📊 Posiciones actuales: {len(cartera)}")
    
    # 2. Backup automático
    backup_file = f"cartera_backup_antes_limpieza_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    shutil.copy2(ARCHIVO, backup_file)
    print(f"💾 Backup creado: {backup_file}")
    
    # 3. Detectar duplicados
    print("\n🔍 Detectando duplicados...")
    contador = {}
    for pos in cartera:
        ticker = pos.get("ticker", "SIN_TICKER")
        contador[ticker] = contador.get(ticker, 0) + 1
    
    duplicados = {k: v for k, v in contador.items() if v > 1}
    
    if not duplicados:
        print("✅ No hay duplicados. La cartera está limpia.")
        return
    
    print(f"\n⚠️  Se encontraron {len(duplicados)} tickers duplicados:")
    for ticker, count in duplicados.items():
        print(f"   - {ticker}: {count} posiciones")
    
    # 4. Preguntar confirmación
    respuesta = input("\n¿Quieres fusionar estas posiciones? (s/n): ").strip().lower()
    if respuesta != 's':
        print("❌ Operación cancelada. El backup está disponible en:", backup_file)
        return
    
    # 5. Fusionar posiciones
    print("\n🔄 Fusionando posiciones...")
    tickers_vistos = {}
    cartera_limpia = []
    
    for pos in cartera:
        ticker = pos.get("ticker", "SIN_TICKER")
        
        if ticker not in tickers_vistos:
            # Primera vez que vemos este ticker
            tickers_vistos[ticker] = len(cartera_limpia)
            cartera_limpia.append(pos)
            
            # Asegurar que tiene los campos nuevos
            if "movimientos" not in pos:
                if "compras" in pos and pos["compras"]:
                    pos["movimientos"] = [
                        {
                            "tipo": "COMPRA",
                            "acciones": c.get("acciones", 0),
                            "precio": c.get("precio", 0),
                            "comision": c.get("comision", 0),
                            "fecha": c.get("fecha", "")
                        }
                        for c in pos["compras"]
                    ]
                else:
                    pos["movimientos"] = []
            
            if "estado" not in pos:
                pos["estado"] = "abierta" if pos.get("acciones", 0) > 0 else "cerrada"
            
            print(f"   ✓ {ticker}: posición base creada")
        else:
            # Ticker duplicado: fusionar en la posición existente
            idx = tickers_vistos[ticker]
            existente = cartera_limpia[idx]
            
            # Fusionar movimientos
            if "movimientos" in pos:
                if "movimientos" not in existente:
                    existente["movimientos"] = []
                existente["movimientos"].extend(pos["movimientos"])
                print(f"   ✓ {ticker}: {len(pos['movimientos'])} movimientos fusionados")
            
            # Fusionar dividendos cobrados
            if "dividendos_cobrados" in pos:
                if "dividendos_cobrados" not in existente:
                    existente["dividendos_cobrados"] = []
                for div in pos["dividendos_cobrados"]:
                    if div not in existente["dividendos_cobrados"]:
                        existente["dividendos_cobrados"].append(div)
            
            # Fusionar splits aplicados
            if "splits_aplicados" in pos:
                if "splits_aplicados" not in existente:
                    existente["splits_aplicados"] = []
                for sp in pos["splits_aplicados"]:
                    if sp not in existente["splits_aplicados"]:
                        existente["splits_aplicados"].append(sp)
            
            # Fusionar fechas de resultados manuales
            if "fechas_resultados_manuales" in pos:
                if "fechas_resultados_manuales" not in existente:
                    existente["fechas_resultados_manuales"] = []
                for f in pos["fechas_resultados_manuales"]:
                    if f not in existente["fechas_resultados_manuales"]:
                        existente["fechas_resultados_manuales"].append(f)
            
            # Si la nueva está abierta, actualizar datos de la existente
            if pos.get("estado") == "abierta":
                existente["estado"] = "abierta"
                existente["acciones"] = pos.get("acciones", 0)
                existente["precio_compra"] = pos.get("precio_compra", 0)
                if pos.get("fecha_compra"):
                    existente["fecha_compra"] = pos["fecha_compra"]
                if pos.get("divisa"):
                    existente["divisa"] = pos["divisa"]
    
    # 6. Ordenar movimientos por fecha
    for pos in cartera_limpia:
        if "movimientos" in pos:
            pos["movimientos"] = sorted(pos["movimientos"], key=lambda x: x.get("fecha", ""))
    
    # 7. Guardar
    datos["cartera"] = cartera_limpia
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    
    print("\n" + "=" * 60)
    print(f"✅ Limpieza completada!")
    print(f"   Posiciones antes: {len(cartera)}")
    print(f"   Posiciones después: {len(cartera_limpia)}")
    print(f"   Posiciones eliminadas: {len(cartera) - len(cartera_limpia)}")
    print(f"💾 Backup disponible en: {backup_file}")
    print("=" * 60)
    print("\n📋 Próximos pasos:")
    print("   1. Ejecuta: streamlit run app_juan.py")
    print("   2. En la app: ⋮ → Clear cache")
    print("   3. Verifica que todo funciona correctamente")

if __name__ == "__main__":
    main()