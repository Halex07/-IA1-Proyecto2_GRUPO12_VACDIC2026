% Robotin - modulo Medicina 

:- encoding(utf8).

% Datos temporales por consulta.
:- dynamic evidencia/3, antecedente/3, declaracion/4, resultado_prueba/4.
:- dynamic medicamento_actual/2, alergia/2, enfermedad_cronica/2.
:- dynamic dato_paciente/3, bitacora/3.
:- dynamic paciente/5, motivo_consulta/2, enfermedad_candidata/2.

% ----------------------------------------------------------------------------
% 1. ESTRUCTURA DE LOS CASOS Y PACIENTES
% ----------------------------------------------------------------------------

% paciente(Caso, Nombre, Edad, PesoKg, Embarazo).
paciente(caso_fiebre, paciente_ana, 24, 60, no).
paciente(caso_digestivo, paciente_bruno, 32, 75, no).
paciente(caso_respiratorio, paciente_carla, 28, 58, no).

% motivo_consulta(Caso, Motivo).
motivo_consulta(caso_fiebre, fiebre_y_dolor_de_cuerpo).
motivo_consulta(caso_digestivo, malestar_digestivo).
motivo_consulta(caso_respiratorio, congestion_y_tos).

% enfermedad_candidata(Caso, Enfermedad).
enfermedad_candidata(caso_fiebre, dengue).
enfermedad_candidata(caso_fiebre, influenza).
enfermedad_candidata(caso_fiebre, covid_19).
enfermedad_candidata(caso_fiebre, faringitis_bacteriana).

enfermedad_candidata(caso_digestivo, gastroenteritis_viral).
enfermedad_candidata(caso_digestivo, intoxicacion_alimentaria).
enfermedad_candidata(caso_digestivo, amebiasis).
enfermedad_candidata(caso_digestivo, gastritis).

enfermedad_candidata(caso_respiratorio, resfriado_comun).
enfermedad_candidata(caso_respiratorio, rinitis_alergica).
enfermedad_candidata(caso_respiratorio, sinusitis).
enfermedad_candidata(caso_respiratorio, bronquitis).

% ----------------------------------------------------------------------------
% 2. DATOS DE LOS PACIENTES
% ----------------------------------------------------------------------------

dato_paciente(paciente_ana, sexo, femenino).
dato_paciente(paciente_ana, ocupacion, estudiante).
dato_paciente(paciente_ana, vacunacion_covid, completa).
dato_paciente(paciente_bruno, sexo, masculino).
dato_paciente(paciente_bruno, ocupacion, empleado).
dato_paciente(paciente_bruno, hidratacion, regular).
dato_paciente(paciente_carla, sexo, femenino).
dato_paciente(paciente_carla, ocupacion, docente).
dato_paciente(paciente_carla, exposicion_polvo, frecuente).

% Alergias conocidas.
alergia(paciente_ana, sulfas).
alergia(paciente_bruno, ninguna).
alergia(paciente_carla, penicilina).

% Enfermedades cronicas.
enfermedad_cronica(paciente_ana, ninguna).
enfermedad_cronica(paciente_bruno, gastritis_cronica).
enfermedad_cronica(paciente_carla, asma).

% Medicamentos que ya utiliza el paciente.
medicamento_actual(paciente_ana, ninguno).
medicamento_actual(paciente_bruno, omeprazol).
medicamento_actual(paciente_carla, salbutamol).

% ----------------------------------------------------------------------------
% 3. EVIDENCIAS CLINICAS
% evidencia(Caso, Tipo, Evidencia).
% Tipos: sintoma, signo, laboratorio.
% Cada caso contiene al menos diez evidencias.
% ----------------------------------------------------------------------------

% Caso 1: fiebre y dolor de cuerpo.
evidencia(caso_fiebre, sintoma, fiebre).
evidencia(caso_fiebre, sintoma, dolor_muscular).
evidencia(caso_fiebre, sintoma, cefalea).
evidencia(caso_fiebre, sintoma, dolor_retroocular).
evidencia(caso_fiebre, sintoma, cansancio).
evidencia(caso_fiebre, signo, temperatura_elevada).
evidencia(caso_fiebre, signo, erupcion_cutanea).
evidencia(caso_fiebre, signo, ausencia_de_exudado_amigdalar).
evidencia(caso_fiebre, laboratorio, plaquetas_disminuidas).
evidencia(caso_fiebre, laboratorio, prueba_influenza_negativa).
evidencia(caso_fiebre, laboratorio, prueba_covid_negativa).
evidencia(caso_fiebre, laboratorio, prueba_dengue_positiva).

% Caso 2: malestar digestivo.
evidencia(caso_digestivo, sintoma, dolor_abdominal).
evidencia(caso_digestivo, sintoma, diarrea).
evidencia(caso_digestivo, sintoma, nauseas).
evidencia(caso_digestivo, sintoma, vomitos).
evidencia(caso_digestivo, sintoma, perdida_apetito).
evidencia(caso_digestivo, signo, fiebre_leve).
evidencia(caso_digestivo, signo, deshidratacion_leve).
evidencia(caso_digestivo, signo, dolor_epigastrico).
evidencia(caso_digestivo, laboratorio, leucocitos_en_heces).
evidencia(caso_digestivo, laboratorio, coprologico_sin_parasitos).
evidencia(caso_digestivo, laboratorio, cultivo_bacteriano_negativo).
evidencia(caso_digestivo, laboratorio, prueba_amebiasis_negativa).

% Caso 3: problema respiratorio.
evidencia(caso_respiratorio, sintoma, congestion_nasal).
evidencia(caso_respiratorio, sintoma, estornudos).
evidencia(caso_respiratorio, sintoma, tos_seca).
evidencia(caso_respiratorio, sintoma, dolor_garganta).
evidencia(caso_respiratorio, sintoma, picazon_nasal).
evidencia(caso_respiratorio, signo, ojos_llorosos).
evidencia(caso_respiratorio, signo, ausencia_de_fiebre).
evidencia(caso_respiratorio, signo, sibilancias_leves).
evidencia(caso_respiratorio, laboratorio, prueba_influenza_negativa).
evidencia(caso_respiratorio, laboratorio, prueba_covid_negativa).
evidencia(caso_respiratorio, laboratorio, secrecion_nasal_clara).
evidencia(caso_respiratorio, laboratorio, radiografia_sin_consolidacion).

% ----------------------------------------------------------------------------
% 4. ANTECEDENTES Y FACTORES DE RIESGO
% antecedente(Caso, Categoria, Valor).
% ----------------------------------------------------------------------------

% Caso fiebre.
antecedente(caso_fiebre, viaje, zona_endemica_dengue).
antecedente(caso_fiebre, exposicion, mosquitos).
antecedente(caso_fiebre, contacto, companero_con_sintomas_febriles).
antecedente(caso_fiebre, evolucion, tres_dias).
antecedente(caso_fiebre, cronico, sin_enfermedad_cronica).

% Caso digestivo.
antecedente(caso_digestivo, alimento, comida_callejera).
antecedente(caso_digestivo, exposicion, alimento_mal_conservado).
antecedente(caso_digestivo, contacto, familiar_con_diarrea).
antecedente(caso_digestivo, evolucion, dos_dias).
antecedente(caso_digestivo, cronico, gastritis_cronica).

% Caso respiratorio.
antecedente(caso_respiratorio, exposicion, polvo).
antecedente(caso_respiratorio, exposicion, polen).
antecedente(caso_respiratorio, contacto, companero_resfriado).
antecedente(caso_respiratorio, evolucion, cinco_dias).
antecedente(caso_respiratorio, cronico, asma).

% ----------------------------------------------------------------------------
% 5. DECLARACIONES DEL PACIENTE / FAMILIAR
% declaracion(Caso, Fuente, Afirmacion, Valor).
% El valor puede ser si, no o un dato descriptivo.
% ----------------------------------------------------------------------------

% Caso fiebre: declaraciones contrastables con la evidencia.
declaracion(caso_fiebre, paciente, tiene_fiebre, si).
declaracion(caso_fiebre, paciente, tuvo_contacto_con_mosquitos, si).
declaracion(caso_fiebre, paciente, tiene_erupcion, no).
declaracion(caso_fiebre, familiar, presenta_dolor_muscular, si).
declaracion(caso_fiebre, paciente, tiene_dolor_retroocular, si).

% Caso digestivo.
declaracion(caso_digestivo, paciente, tiene_diarrea, si).
declaracion(caso_digestivo, paciente, comio_en_la_calle, no).
declaracion(caso_digestivo, familiar, tiene_vomitos, si).
declaracion(caso_digestivo, paciente, tiene_dolor_abdominal, si).
declaracion(caso_digestivo, paciente, consume_alimentos_mal_conservados, no).

% Caso respiratorio.
declaracion(caso_respiratorio, paciente, tiene_tos, si).
declaracion(caso_respiratorio, paciente, tiene_fiebre, si).
declaracion(caso_respiratorio, familiar, presenta_estornudos, si).
declaracion(caso_respiratorio, paciente, tiene_alergia_al_polvo, no).
declaracion(caso_respiratorio, paciente, tiene_congestion, si).

% ----------------------------------------------------------------------------
% 6. RESULTADOS DE PRUEBAS
% resultado_prueba(Caso, Prueba, Resultado, Interpretacion).
% ----------------------------------------------------------------------------

resultado_prueba(caso_fiebre, prueba_dengue, positiva, compatible_con_dengue).
resultado_prueba(caso_fiebre, prueba_influenza, negativa, reduce_sospecha_influenza).
resultado_prueba(caso_fiebre, prueba_covid, negativa, reduce_sospecha_covid).
resultado_prueba(caso_fiebre, hemograma, plaquetas_bajas, requiere_valoracion_medica).

resultado_prueba(caso_digestivo, coprologico, sin_parasitos, reduce_sospecha_amebiasis).
resultado_prueba(caso_digestivo, cultivo, negativo, reduce_sospecha_bacteriana).
resultado_prueba(caso_digestivo, examen_heces, leucocitos_presentes, evidencia_inflamatoria).

resultado_prueba(caso_respiratorio, prueba_influenza, negativa, reduce_sospecha_influenza).
resultado_prueba(caso_respiratorio, prueba_covid, negativa, reduce_sospecha_covid).
resultado_prueba(caso_respiratorio, radiografia, sin_consolidacion, sin_hallazgo_de_consolidacion).

% Reinicia únicamente los datos dinámicos de un caso, sin borrar el conocimiento
% estático ni los demás pacientes. Los datos personales del paciente se limpian
% por separado cuando se inicia una sesión nueva.
limpiar_consulta(Caso) :-
    retractall(evidencia(Caso, _, _)),
    retractall(antecedente(Caso, _, _)),
    retractall(declaracion(Caso, _, _, _)),
    retractall(resultado_prueba(Caso, _, _, _)).

limpiar_datos_paciente(Paciente) :-
    retractall(medicamento_actual(Paciente, _)),
    retractall(alergia(Paciente, _)),
    retractall(enfermedad_cronica(Paciente, _)),
    retractall(dato_paciente(Paciente, _, _)).

% Inserción sin duplicados.
agregar_evidencia(Caso, Tipo, E) :-
    (evidencia(Caso, Tipo, E) -> true ; assertz(evidencia(Caso, Tipo, E))).
agregar_antecedente(Caso, Tipo, Valor) :-
    (antecedente(Caso, Tipo, Valor) -> true ; assertz(antecedente(Caso, Tipo, Valor))).
agregar_declaracion(Caso, Fuente, Afirmacion, Valor) :-
    assertz(declaracion(Caso, Fuente, Afirmacion, Valor)).
agregar_resultado_prueba(Caso, Prueba, Resultado, Interpretacion) :-
    assertz(resultado_prueba(Caso, Prueba, Resultado, Interpretacion)).
