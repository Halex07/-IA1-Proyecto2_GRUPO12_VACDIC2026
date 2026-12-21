import prolog_service as servicio


def main():

    print("\n========== ROBOTIN ==========")

    # 1. Diagnostico
    diagnostico = servicio.diagnosticar("caso_fiebre")

    print("\nDIAGNOSTICO")
    print(diagnostico)

    # 2. Enfermedades candidatas
    candidatas = servicio.obtener_enfermedades_candidatas(
        "caso_fiebre"
    )

    print("\nENFERMEDADES CANDIDATAS")
    print(candidatas)

    # 3. Contradicciones
    contradicciones = servicio.obtener_contradicciones(
        "caso_fiebre"
    )

    print("\nCONTRADICCIONES")

    for contradiccion in contradicciones:
        print("-", contradiccion)

    # 4. Medicamentos seguros
    medicamentos = servicio.obtener_medicamentos_seguros(
        "caso_fiebre",
        "dengue"
    )

    print("\nMEDICAMENTOS SEGUROS")
    print(medicamentos)

    # 5. Interacciones
    interacciones = servicio.verificar_interacciones(
        ["ibuprofeno", "aspirina"]
    )

    print("\nINTERACCIONES")

    for interaccion in interacciones:
        print("-", interaccion)

    print("\n========== FIN DE PRUEBAS ==========")


if __name__ == "__main__":
    main()