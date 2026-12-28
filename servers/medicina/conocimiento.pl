% ============================================================================
% Inteligencia Artificial 1
%
% Archivo: logic_detective.pl
% Ejecucion:
%   swipl -s logic_detective.pl
%   ?- cargar_demo.
%   ?- informe_caso(caso_fiebre).
%
% ============================================================================

:- encoding(utf8).

% --- Adaptación Proyecto 2 (Robotín) --------------------------------------
% Las secciones 1-23 son la base del Proyecto 1 sin cambios de lógica. Las
% adiciones están marcadas con "PY2" y agrupadas al final (sección 24).
:- discontiguous sintoma_caracteristico/2, signo_caracteristico/2,
                 criterio_riesgo/2, prueba_caracteristica/3,
                 condicion_del_caso/2, requiere_referencia_medica/2,
                 medicamento_no_seguro/3, condicion_paciente/2, contraindicacion/2.
% PY2: los casos reales se crean y se borran en cada consulta.
:- dynamic paciente/5, motivo_consulta/2, enfermedad_candidata/2, sospecha_clinica/2.

:- dynamic evidencia/3.
:- dynamic antecedente/3.
:- dynamic declaracion/4.
:- dynamic resultado_prueba/4.
:- dynamic medicamento_actual/2.
:- dynamic alergia/2.
:- dynamic enfermedad_cronica/2.
:- dynamic dato_paciente/3.
:- dynamic bitacora/3.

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

% ----------------------------------------------------------------------------
% 7. PERFIL DE ENFERMEDADES
% sintoma_caracteristico(Enfermedad, Sintoma).
% signo_caracteristico(Enfermedad, Signo).
% prueba_caracteristica(Enfermedad, Prueba, Resultado).
% ----------------------------------------------------------------------------

% Dengue.
sintoma_caracteristico(dengue, fiebre).
sintoma_caracteristico(dengue, dolor_muscular).
sintoma_caracteristico(dengue, cefalea).
sintoma_caracteristico(dengue, dolor_retroocular).
sintoma_caracteristico(dengue, cansancio).
signo_caracteristico(dengue, erupcion_cutanea).
signo_caracteristico(dengue, temperatura_elevada).
prueba_caracteristica(dengue, prueba_dengue, positiva).
criterio_riesgo(dengue, zona_endemica_dengue).
criterio_riesgo(dengue, mosquitos).

% Influenza.
sintoma_caracteristico(influenza, fiebre).
sintoma_caracteristico(influenza, dolor_muscular).
sintoma_caracteristico(influenza, cefalea).
sintoma_caracteristico(influenza, cansancio).
sintoma_caracteristico(influenza, tos_seca).
prueba_caracteristica(influenza, prueba_influenza, positiva).

% COVID-19.
sintoma_caracteristico(covid_19, fiebre).
sintoma_caracteristico(covid_19, tos_seca).
sintoma_caracteristico(covid_19, cansancio).
sintoma_caracteristico(covid_19, dolor_garganta).
prueba_caracteristica(covid_19, prueba_covid, positiva).

% Faringitis bacteriana.
sintoma_caracteristico(faringitis_bacteriana, fiebre).
sintoma_caracteristico(faringitis_bacteriana, dolor_garganta).
signo_caracteristico(faringitis_bacteriana, exudado_amigdalar).
signo_caracteristico(faringitis_bacteriana, ganglios_cervicales_inflamados).

% Gastroenteritis viral.
sintoma_caracteristico(gastroenteritis_viral, diarrea).
sintoma_caracteristico(gastroenteritis_viral, nauseas).
sintoma_caracteristico(gastroenteritis_viral, vomitos).
sintoma_caracteristico(gastroenteritis_viral, dolor_abdominal).
criterio_riesgo(gastroenteritis_viral, familiar_con_diarrea).

% Intoxicacion alimentaria.
sintoma_caracteristico(intoxicacion_alimentaria, diarrea).
sintoma_caracteristico(intoxicacion_alimentaria, nauseas).
sintoma_caracteristico(intoxicacion_alimentaria, vomitos).
sintoma_caracteristico(intoxicacion_alimentaria, dolor_abdominal).
criterio_riesgo(intoxicacion_alimentaria, comida_callejera).
criterio_riesgo(intoxicacion_alimentaria, alimento_mal_conservado).

% Amebiasis.
sintoma_caracteristico(amebiasis, diarrea).
sintoma_caracteristico(amebiasis, dolor_abdominal).
sintoma_caracteristico(amebiasis, perdida_apetito).
prueba_caracteristica(amebiasis, prueba_amebiasis, positiva).

% Gastritis.
sintoma_caracteristico(gastritis, dolor_abdominal).
sintoma_caracteristico(gastritis, nauseas).
sintoma_caracteristico(gastritis, perdida_apetito).
signo_caracteristico(gastritis, dolor_epigastrico).

% Resfriado comun.
sintoma_caracteristico(resfriado_comun, congestion_nasal).
sintoma_caracteristico(resfriado_comun, estornudos).
sintoma_caracteristico(resfriado_comun, tos_seca).
sintoma_caracteristico(resfriado_comun, dolor_garganta).
criterio_riesgo(resfriado_comun, companero_resfriado).

% Rinitis alergica.
sintoma_caracteristico(rinitis_alergica, congestion_nasal).
sintoma_caracteristico(rinitis_alergica, estornudos).
sintoma_caracteristico(rinitis_alergica, picazon_nasal).
signo_caracteristico(rinitis_alergica, ojos_llorosos).
criterio_riesgo(rinitis_alergica, polvo).
criterio_riesgo(rinitis_alergica, polen).

% Sinusitis.
sintoma_caracteristico(sinusitis, congestion_nasal).
sintoma_caracteristico(sinusitis, cefalea).
sintoma_caracteristico(sinusitis, dolor_facial).
signo_caracteristico(sinusitis, secrecion_nasal_purulenta).

% Bronquitis.
sintoma_caracteristico(bronquitis, tos_seca).
sintoma_caracteristico(bronquitis, tos_productiva).
sintoma_caracteristico(bronquitis, cansancio).
signo_caracteristico(bronquitis, sibilancias_leves).

% ----------------------------------------------------------------------------
% 8. CRITERIOS DE EXCLUSION
% criterio_exclusion(Enfermedad, TipoEvidencia).
% Una exclusion positiva descarta la enfermedad en el modelo academico.
% ----------------------------------------------------------------------------

criterio_exclusion(influenza, prueba_influenza_negativa).
criterio_exclusion(covid_19, prueba_covid_negativa).
criterio_exclusion(amebiasis, prueba_amebiasis_negativa).
criterio_exclusion(amebiasis, coprologico_sin_parasitos).
criterio_exclusion(intoxicacion_alimentaria, cultivo_bacteriano_negativo).
criterio_exclusion(sinusitis, ausencia_de_secrecion_purulenta).
criterio_exclusion(bronquitis, radiografia_sin_consolidacion).

% ----------------------------------------------------------------------------
% 9. ENFERMEDADES ASOCIADAS Y SIGNOS DE ALARMA
% ----------------------------------------------------------------------------

enfermedad_asociada(dengue, deshidratacion).
enfermedad_asociada(dengue, dengue_con_signos_de_alarma).
enfermedad_asociada(gastroenteritis_viral, deshidratacion).
enfermedad_asociada(intoxicacion_alimentaria, deshidratacion).
enfermedad_asociada(asma, broncoespasmo).
enfermedad_asociada(bronquitis, broncoespasmo).
enfermedad_asociada(sinusitis, infeccion_secundaria).

signo_alarma(dolor_abdominal_intenso).
signo_alarma(vomitos_persistentes).
signo_alarma(sangrado).
signo_alarma(dificultad_respiratoria).
signo_alarma(confusion).
signo_alarma(desmayo).
signo_alarma(deshidratacion_severa).
signo_alarma(dolor_toracico).

% ----------------------------------------------------------------------------
% 10. CATALOGO DE MEDICAMENTOS (15)
% medicamento(Id, PrincipioActivo, Indicacion, Grupo).
% contraindicacion(Id, Condicion).
% interaccion(Id, MedicamentoConElQueInteractua, Descripcion).
% No se incluyen dosis: requieren valoracion profesional.
% ----------------------------------------------------------------------------

medicamento(paracetamol, paracetamol, fiebre_y_dolor, analgesico).
medicamento(ibuprofeno, ibuprofeno, dolor_e_inflamacion, aine).
medicamento(aspirina, acido_acetilsalicilico, dolor_y_fiebre, aine).
medicamento(loratadina, loratadina, rinitis_alergica, antihistaminico).
medicamento(cetirizina, cetirizina, rinitis_alergica, antihistaminico).
medicamento(salina_nasal, solucion_salina, congestion_nasal, soporte).
medicamento(omeprazol, omeprazol, acidez_y_gastritis, protector_gastrico).
medicamento(sales_rehidratacion, sales_de_rehidratacion_oral, deshidratacion_leve, rehidratacion).
medicamento(ondansetron, ondansetron, nauseas_y_vomitos, antiemetico).
medicamento(azitromicina, azitromicina, infeccion_bacteriana_seleccionada, antibiotico).
medicamento(amoxicilina, amoxicilina, infeccion_bacteriana_seleccionada, antibiotico).
medicamento(metronidazol, metronidazol, infeccion_por_protozoos_seleccionada, antiparasitario).
medicamento(dextrometorfano, dextrometorfano, tos_seca, antitusivo).
medicamento(ambroxol, ambroxol, tos_con_flema, mucolitico).
medicamento(salbutamol, salbutamol, broncoespasmo, broncodilatador).

% Indicaciones relacionadas con enfermedades.
indicado_para(paracetamol, dengue).
indicado_para(paracetamol, influenza).
indicado_para(paracetamol, covid_19).
indicado_para(paracetamol, faringitis_bacteriana).
indicado_para(paracetamol, gastroenteritis_viral).
indicado_para(paracetamol, intoxicacion_alimentaria).
indicado_para(paracetamol, resfriado_comun).
indicado_para(paracetamol, sinusitis).
indicado_para(paracetamol, bronquitis).
indicado_para(ibuprofeno, influenza).
indicado_para(ibuprofeno, resfriado_comun).
indicado_para(ibuprofeno, sinusitis).
indicado_para(loratadina, rinitis_alergica).
indicado_para(cetirizina, rinitis_alergica).
indicado_para(salina_nasal, resfriado_comun).
indicado_para(salina_nasal, rinitis_alergica).
indicado_para(salina_nasal, sinusitis).
indicado_para(omeprazol, gastritis).
indicado_para(sales_rehidratacion, gastroenteritis_viral).
indicado_para(sales_rehidratacion, intoxicacion_alimentaria).
indicado_para(ondansetron, gastroenteritis_viral).
indicado_para(ondansetron, intoxicacion_alimentaria).
indicado_para(azitromicina, faringitis_bacteriana).
indicado_para(azitromicina, bronquitis).
indicado_para(amoxicilina, faringitis_bacteriana).
indicado_para(amoxicilina, sinusitis).
indicado_para(metronidazol, amebiasis).
indicado_para(dextrometorfano, resfriado_comun).
indicado_para(dextrometorfano, bronquitis).
indicado_para(ambroxol, bronquitis).
indicado_para(salbutamol, bronquitis).

% Contraindicaciones y precauciones modeladas para el ejercicio.
contraindicacion(ibuprofeno, sospecha_dengue).
contraindicacion(ibuprofeno, gastritis_cronica).
contraindicacion(aspirina, sospecha_dengue).
contraindicacion(aspirina, menor_de_edad).
contraindicacion(amoxicilina, alergia_penicilina).
contraindicacion(azitromicina, interaccion_con_medicamento_actual).
contraindicacion(metronidazol, embarazo_sin_valoracion).
contraindicacion(ondansetron, interaccion_con_medicamento_actual).
contraindicacion(dextrometorfano, interaccion_con_medicamento_actual).

% Interacciones simplificadas para demostracion.
interaccion(ibuprofeno, omeprazol, requiere_revision_por_gastritis).
interaccion(aspirina, ibuprofeno, aumenta_riesgo_efectos_adversos).
interaccion(azitromicina, salbutamol, requiere_revision_de_riesgo_cardiaco).
interaccion(ondansetron, salbutamol, requiere_revision_profesional).
interaccion(dextrometorfano, medicamento_sedante, puede_aumentar_sedacion).

% ----------------------------------------------------------------------------
% 11. RELACION ENTRE DECLARACIONES Y EVIDENCIAS
% declaracion_evidencia(Afirmacion, Evidencia, ValorQueCoincide).
% ----------------------------------------------------------------------------

declaracion_evidencia(tiene_fiebre, fiebre, si).
declaracion_evidencia(tiene_fiebre, ausencia_de_fiebre, no).
declaracion_evidencia(tiene_erupcion, erupcion_cutanea, si).
declaracion_evidencia(tiene_erupcion, erupcion_cutanea, no).
declaracion_evidencia(presenta_dolor_muscular, dolor_muscular, si).
declaracion_evidencia(tiene_dolor_retroocular, dolor_retroocular, si).
declaracion_evidencia(tiene_diarrea, diarrea, si).
declaracion_evidencia(tiene_vomitos, vomitos, si).
declaracion_evidencia(tiene_dolor_abdominal, dolor_abdominal, si).
declaracion_evidencia(comio_en_la_calle, comida_callejera, si).
declaracion_evidencia(consume_alimentos_mal_conservados, alimento_mal_conservado, si).
declaracion_evidencia(tiene_tos, tos_seca, si).
declaracion_evidencia(tiene_congestion, congestion_nasal, si).
declaracion_evidencia(presenta_estornudos, estornudos, si).
declaracion_evidencia(tiene_alergia_al_polvo, polvo, si).

% ----------------------------------------------------------------------------
% 12. PREDICADOS AUXILIARES Y CONSULTAS DE EVIDENCIA
% ----------------------------------------------------------------------------

hay_evidencia(Caso, E) :-
    evidencia(Caso, _, E).

hay_sintoma(Caso, S) :-
    evidencia(Caso, sintoma, S).

hay_signo(Caso, S) :-
    evidencia(Caso, signo, S).

hay_prueba(Caso, P, R) :-
    resultado_prueba(Caso, P, R, _).

hay_antecedente(Caso, V) :-
    antecedente(Caso, _, V).

% Recursividad sobre listas: verifica si todos los elementos estan presentes.
todos_presentes(_, []).
todos_presentes(Caso, [H|T]) :-
    hay_evidencia(Caso, H),
    todos_presentes(Caso, T).

% Recursividad sobre listas: cuenta coincidencias.
contar_coincidencias(_, [], 0).
contar_coincidencias(Caso, [H|T], Total) :-
    contar_coincidencias(Caso, T, Parcial),
    ( hay_evidencia(Caso, H) ->
        Total is Parcial + 1
    ;
        Total = Parcial
    ).

% Obtiene todas las evidencias de un caso.
lista_evidencias(Caso, Lista) :-
    findall(E, evidencia(Caso, _, E), L0),
    sort(L0, Lista).

% Obtiene todas las enfermedades candidatas de un caso.
lista_candidatas(Caso, Lista) :-
    findall(E, enfermedad_candidata(Caso, E), L0),
    sort(L0, Lista).

% ----------------------------------------------------------------------------
% 13. REGLAS DE COMPATIBILIDAD Y CRITERIOS
% ----------------------------------------------------------------------------

% Una enfermedad es compatible si presenta al menos un sintoma caracteristico.
enfermedad_compatible(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    sintoma_caracteristico(Enfermedad, Sintoma),
    hay_sintoma(Caso, Sintoma).

% Compatibilidad por signo.
compatible_por_signo(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    signo_caracteristico(Enfermedad, Signo),
    hay_signo(Caso, Signo).

% Compatibilidad por factor de riesgo.
compatible_por_riesgo(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    criterio_riesgo(Enfermedad, Riesgo),
    antecedente(Caso, _, Riesgo).

% Compatibilidad por resultado de prueba.
compatible_por_prueba(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    prueba_caracteristica(Enfermedad, Prueba, Resultado),
    hay_prueba(Caso, Prueba, Resultado).

% Criterios minimos: al menos dos sintomas o una prueba positiva especifica.
cumple_criterio_minimo(Caso, Enfermedad) :-
    findall(S, (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), Sintomas),
    length(Sintomas, N),
    N >= 2,
    !.
cumple_criterio_minimo(Caso, Enfermedad) :-
    compatible_por_prueba(Caso, Enfermedad).

% Una enfermedad se descarta si hay una evidencia de exclusion asociada.
diagnostico_descartado(Caso, Enfermedad, Evidencia) :-
    enfermedad_candidata(Caso, Enfermedad),
    criterio_exclusion(Enfermedad, Evidencia),
    hay_evidencia(Caso, Evidencia).

% Enfermedad no descartada: no se encuentra evidencia de exclusion.
diagnostico_no_descartado(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    \+ diagnostico_descartado(Caso, Enfermedad, _).

% Candidata que cumple criterios y no esta descartada.
diagnostico_elegible(Caso, Enfermedad) :-
    cumple_criterio_minimo(Caso, Enfermedad),
    diagnostico_no_descartado(Caso, Enfermedad).

% ----------------------------------------------------------------------------
% 14. PUNTUACION Y NIVEL DE PROBABILIDAD (MODELO ACADEMICO)
% ----------------------------------------------------------------------------

% Cada sintoma caracteristico suma 2 puntos.
puntos_sintomas(Caso, Enfermedad, Puntos) :-
    findall(S, (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), Lista),
    length(Lista, N),
    Puntos is N * 2.

% Cada signo caracteristico suma 2 puntos.
puntos_signos(Caso, Enfermedad, Puntos) :-
    findall(S, (signo_caracteristico(Enfermedad, S), hay_signo(Caso, S)), Lista),
    length(Lista, N),
    Puntos is N * 2.

% Cada factor de riesgo suma 1 punto.
puntos_riesgos(Caso, Enfermedad, Puntos) :-
    findall(R, (criterio_riesgo(Enfermedad, R), antecedente(Caso, _, R)), Lista),
    length(Lista, N),
    Puntos is N.

% Una prueba positiva especifica suma 5 puntos.
puntos_pruebas(Caso, Enfermedad, 5) :-
    compatible_por_prueba(Caso, Enfermedad),
    !.
puntos_pruebas(_, _, 0).

% Una exclusion resta 100 puntos y provoca descarte.
puntos_exclusion(Caso, Enfermedad, -100) :-
    diagnostico_descartado(Caso, Enfermedad, _),
    !.
puntos_exclusion(_, _, 0).

puntaje_diagnostico(Caso, Enfermedad, Total) :-
    puntos_sintomas(Caso, Enfermedad, PS),
    puntos_signos(Caso, Enfermedad, PG),
    puntos_riesgos(Caso, Enfermedad, PR),
    puntos_pruebas(Caso, Enfermedad, PP),
    puntos_exclusion(Caso, Enfermedad, PE),
    Total is PS + PG + PR + PP + PE.

nivel_probabilidad(Caso, Enfermedad, descartado) :-
    diagnostico_descartado(Caso, Enfermedad, _),
    !.
nivel_probabilidad(Caso, Enfermedad, alto) :-
    puntaje_diagnostico(Caso, Enfermedad, P),
    P >= 9,
    !.
nivel_probabilidad(Caso, Enfermedad, medio) :-
    puntaje_diagnostico(Caso, Enfermedad, P),
    P >= 4,
    !.
nivel_probabilidad(Caso, Enfermedad, bajo) :-
    puntaje_diagnostico(Caso, Enfermedad, _).

% Devuelve resultados ordenables como pares Puntaje-Enfermedad.
puntaje_par(Caso, Puntaje-Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    puntaje_diagnostico(Caso, Enfermedad, Puntaje),
    diagnostico_elegible(Caso, Enfermedad).

% Selecciona el diagnostico con mayor puntuacion.
diagnostico_mas_probable(Caso, Enfermedad, Puntaje) :-
    findall(P-E, puntaje_par(Caso, P-E), Pares),
    Pares \= [],
    keysort(Pares, Ordenados),
    last(Ordenados, Puntaje-Enfermedad),
    !.

% Si no existe diagnostico elegible, se solicita evaluacion profesional.
diagnostico_mas_probable(Caso, requiere_evaluacion_medica, 0) :-
    \+ (puntaje_par(Caso, _, _)).

% ----------------------------------------------------------------------------
% 15. DETECCION DE CONTRADICCIONES
% ----------------------------------------------------------------------------

% Contradiccion entre dos declaraciones sobre la misma afirmacion.
contradiccion_declaraciones(Caso, Afirmacion, Fuente1, Valor1, Fuente2, Valor2) :-
    declaracion(Caso, Fuente1, Afirmacion, Valor1),
    declaracion(Caso, Fuente2, Afirmacion, Valor2),
    Fuente1 @< Fuente2,
    Valor1 \= Valor2.

% Contradiccion entre declaracion y evidencia clinica.
contradiccion_evidencia_declaracion(Caso, Fuente, Afirmacion, Valor, Evidencia) :-
    declaracion(Caso, Fuente, Afirmacion, Valor),
    declaracion_evidencia(Afirmacion, Evidencia, ValorEsperado),
    Valor \= ValorEsperado,
    hay_evidencia(Caso, Evidencia).

% Lista de contradicciones encontradas.
lista_contradicciones(Caso, Lista) :-
    findall(
        contradiccion_declaracion(A, F1, V1, F2, V2),
        contradiccion_declaraciones(Caso, A, F1, V1, F2, V2),
        L1
    ),
    findall(
        contradiccion_evidencia(F, A, V, E),
        contradiccion_evidencia_declaracion(Caso, F, A, V, E),
        L2
    ),
    append(L1, L2, L),
    sort(L, Lista).

% ----------------------------------------------------------------------------
% 16. SIGNOS DE ALARMA Y REFERENCIA MEDICA
% ----------------------------------------------------------------------------

hay_signo_alarma(Caso, Signo) :-
    hay_evidencia(Caso, Signo),
    signo_alarma(Signo).

requiere_referencia_medica(Caso, Motivo) :-
    hay_signo_alarma(Caso, Motivo),
    !.

requiere_referencia_medica(Caso, sospecha_dengue_con_plaquetas_bajas) :-
    enfermedad_candidata(Caso, dengue),
    hay_evidencia(Caso, prueba_dengue_positiva),
    hay_evidencia(Caso, plaquetas_disminuidas),
    !.

requiere_referencia_medica(Caso, enfermedad_cronica_relevante) :-
    paciente(Caso, Paciente, _, _, _),
    enfermedad_cronica(Paciente, asma),
    hay_evidencia(Caso, sibilancias_leves),
    !.

% ----------------------------------------------------------------------------
% 17. SEGURIDAD FARMACOLOGICA
% ----------------------------------------------------------------------------

% Identifica al paciente asociado con el caso.
paciente_de_caso(Caso, Paciente) :-
    paciente(Caso, Paciente, _, _, _).

% Condiciones personales que pueden impedir o limitar un medicamento.
condicion_paciente(Paciente, alergia_penicilina) :-
    alergia(Paciente, penicilina).
condicion_paciente(Paciente, gastritis_cronica) :-
    enfermedad_cronica(Paciente, gastritis_cronica).
condicion_paciente(Paciente, menor_de_edad) :-
    dato_edad(Paciente, Edad),
    Edad < 18.
condicion_paciente(Paciente, embarazo_sin_valoracion) :-
    paciente(_, Paciente, _, _, si).

dato_edad(Paciente, Edad) :-
    paciente(_, Paciente, Edad, _, _).

% Sospecha de dengue impide sugerir AINE en este ejemplo.
condicion_del_caso(Caso, sospecha_dengue) :-
    enfermedad_candidata(Caso, dengue),
    (compatible_por_signo(Caso, dengue); compatible_por_riesgo(Caso, dengue); compatible_por_prueba(Caso, dengue)),
    !.

% Busca interacciones con medicamentos actuales.
interaccion_con_actual(Paciente, Medicamento, Actual, Descripcion) :-
    medicamento_actual(Paciente, Actual),
    Actual \= ninguno,
    % PY2: la interacción vale en ambos sentidos (en el Proyecto 1 solo en uno).
    ( interaccion(Medicamento, Actual, Descripcion)
    ; interaccion(Actual, Medicamento, Descripcion) ).

% Devuelve una razon de exclusion para el medicamento.
medicamento_no_seguro(Caso, Medicamento, alergia(Al)) :-
    paciente_de_caso(Caso, Paciente),
    alergia(Paciente, Al),
    Al \= ninguna,
    medicamento(Medicamento, Principio, _, _),
    principio_alergeno(Principio, Al),
    !.

medicamento_no_seguro(Caso, Medicamento, condicion(Condicion)) :-
    paciente_de_caso(Caso, Paciente),
    contraindicacion(Medicamento, Condicion),
    condicion_paciente(Paciente, Condicion),
    !.

medicamento_no_seguro(Caso, Medicamento, condicion_del_caso(Condicion)) :-
    contraindicacion(Medicamento, Condicion),
    condicion_del_caso(Caso, Condicion),
    !.

medicamento_no_seguro(Caso, Medicamento, interaccion(Actual, Descripcion)) :-
    paciente_de_caso(Caso, Paciente),
    interaccion_con_actual(Paciente, Medicamento, Actual, Descripcion),
    !.

% Relacion simplificada entre principio activo y alergia.
principio_alergeno(amoxicilina, penicilina).
principio_alergeno(azitromicina, macrolidos).

% Un medicamento se considera candidato seguro solo si no hay razon de descarte.
medicamento_seguro(Caso, Enfermedad, Medicamento) :-
    indicado_para(Medicamento, Enfermedad),
    medicamento(Medicamento, _, _, _),
    \+ medicamento_no_seguro(Caso, Medicamento, _),
    \+ requiere_referencia_medica(Caso, _).

% Alternativas seguras para un medicamento descartado:
% se buscan otros medicamentos indicados para la misma enfermedad.
alternativa_segura(Caso, Enfermedad, MedicamentoDescartado, Alternativa) :-
    medicamento_no_seguro(Caso, MedicamentoDescartado, _),
    medicamento_seguro(Caso, Enfermedad, Alternativa),
    Alternativa \= MedicamentoDescartado.

% ----------------------------------------------------------------------------
% 18. RECOMENDACION FARMACOLOGICA
% ----------------------------------------------------------------------------

recomendacion_tratamiento(Caso, referir_a_medico(Motivo)) :-
    requiere_referencia_medica(Caso, Motivo),
    !.

recomendacion_tratamiento(Caso, medicamento(Enfermedad, Medicamento)) :-
    diagnostico_mas_probable(Caso, Enfermedad, _),
    Enfermedad \= requiere_evaluacion_medica,
    medicamento_seguro(Caso, Enfermedad, Medicamento),
    !.

recomendacion_tratamiento(_, requiere_revision_profesional) :-
    !.

lista_medicamentos_seguros(Caso, Enfermedad, Lista) :-
    findall(M, medicamento_seguro(Caso, Enfermedad, M), L0),
    sort(L0, Lista).

lista_medicamentos_descartados(Caso, Lista) :-
    findall(M-R, medicamento_no_seguro(Caso, M, R), L0),
    sort(L0, Lista).

% ----------------------------------------------------------------------------
% 19. EXPLICACION DEL RAZONAMIENTO
% ----------------------------------------------------------------------------

explicacion_diagnostico(Caso, Enfermedad, explicacion(Reglas, Evidencias, Puntaje)) :-
    findall(sintoma(S), (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), RS),
    findall(signo(S), (signo_caracteristico(Enfermedad, S), hay_signo(Caso, S)), RG),
    findall(riesgo(R), (criterio_riesgo(Enfermedad, R), antecedente(Caso, _, R)), RR),
    findall(prueba(P, V), (prueba_caracteristica(Enfermedad, P, V), hay_prueba(Caso, P, V)), RP),
    append([RS, RG, RR, RP], Reglas),
    findall(E, (evidencia(Caso, _, E), (sintoma_caracteristico(Enfermedad, E); signo_caracteristico(Enfermedad, E))), Evidencias),
    puntaje_diagnostico(Caso, Enfermedad, Puntaje).

explicacion_descartes(Caso, Enfermedad, descartado_por(Evidencia)) :-
    diagnostico_descartado(Caso, Enfermedad, Evidencia).

% ----------------------------------------------------------------------------
% 20. BITACORA DE CONSULTA
% ----------------------------------------------------------------------------

registrar_accion(Caso, Usuario, Accion) :-
    get_time(Tiempo),
    assertz(bitacora(Caso, Usuario, registro(Tiempo, Accion))).

ver_bitacora(Caso) :-
    bitacora(Caso, Usuario, Registro),
    format('Usuario: ~w | ~w~n', [Usuario, Registro]),
    fail.
ver_bitacora(_).

% ----------------------------------------------------------------------------
% 21. PISTAS PARA LA INVESTIGACION
% ----------------------------------------------------------------------------

pista(caso_fiebre, 'Investigue la exposicion a mosquitos y revise el recuento de plaquetas antes de considerar analgesicos antiinflamatorios.').
pista(caso_digestivo, 'Pregunte por alimentos consumidos recientemente, conservacion de alimentos y tiempo de evolucion.').
pista(caso_respiratorio, 'Compare la presencia de picazon, estornudos y ojos llorosos con fiebre y hallazgos de imagen.').

consultar_pista(Caso) :-
    pista(Caso, Texto),
    format('PISTA: ~w~n', [Texto]).

% ----------------------------------------------------------------------------
% 22. INFORMES
% ----------------------------------------------------------------------------

imprimir_lista([]) :-
    writeln('  - Ninguno').
imprimir_lista([H|T]) :-
    format('  - ~w~n', [H]),
    imprimir_lista(T).

imprimir_candidatas(Caso) :-
    writeln('Enfermedades candidatas:'),
    lista_candidatas(Caso, Lista),
    imprimir_lista(Lista).

imprimir_evidencias(Caso) :-
    writeln('Evidencias registradas:'),
    forall(evidencia(Caso, Tipo, E),
           format('  - ~w: ~w~n', [Tipo, E])).

imprimir_diagnosticos(Caso) :-
    writeln('Evaluacion de diagnosticos:'),
    forall(
        enfermedad_candidata(Caso, E),
        (
            puntaje_diagnostico(Caso, E, P),
            (diagnostico_descartado(Caso, E, R) ->
                format('  - ~w: DESCARTADO por ~w (puntaje ~w)~n', [E, R, P])
            ;
                nivel_probabilidad(Caso, E, Nivel),
                format('  - ~w: ~w (puntaje ~w)~n', [E, Nivel, P])
            )
        )
    ).

imprimir_contradicciones(Caso) :-
    writeln('Contradicciones detectadas:'),
    lista_contradicciones(Caso, Lista),
    imprimir_lista(Lista).

imprimir_diagnostico_final(Caso) :-
    diagnostico_mas_probable(Caso, E, P),
    format('Diagnostico mas probable: ~w (puntaje ~w)~n', [E, P]),
    (E == requiere_evaluacion_medica ->
        writeln('No hay evidencia suficiente; se requiere valoracion profesional.')
    ;
        (explicacion_diagnostico(Caso, E, Exp) ->
            format('Explicacion logica: ~w~n', [Exp])
        ;
            true
        )
    ).

imprimir_tratamiento(Caso) :-
    writeln('Tratamiento / seguridad:'),
    (requiere_referencia_medica(Caso, Motivo) ->
        format('  - Referir a un profesional de salud: ~w~n', [Motivo])
    ;
        diagnostico_mas_probable(Caso, E, _),
        (E == requiere_evaluacion_medica ->
            writeln('  - No recomendar medicamento: diagnostico no concluyente.')
        ;
            lista_medicamentos_seguros(Caso, E, Seguros),
            format('  - Medicamentos candidatos seguros en el modelo: ~w~n', [Seguros]),
            lista_medicamentos_descartados(Caso, Descartados),
            format('  - Medicamentos descartados: ~w~n', [Descartados])
        )
    ).

informe_caso(Caso) :-
    paciente(Caso, Paciente, Edad, Peso, Embarazo),
    format('~n==================================================~n', []),
    format('INFORME LOGIC DETECTIVE - ~w~n', [Caso]),
    format('Paciente: ~w | Edad: ~w | Peso: ~w kg | Embarazo: ~w~n',
           [Paciente, Edad, Peso, Embarazo]),
    (motivo_consulta(Caso, Motivo) -> format('Motivo: ~w~n', [Motivo]); true),
    format('==================================================~n', []),
    imprimir_candidatas(Caso),
    nl,
    imprimir_evidencias(Caso),
    nl,
    imprimir_diagnosticos(Caso),
    nl,
    imprimir_contradicciones(Caso),
    nl,
    imprimir_diagnostico_final(Caso),
    nl,
    imprimir_tratamiento(Caso),
    format('==================================================~n', []).

% ----------------------------------------------------------------------------
% 23. CONSULTAS GENERALES SOLICITADAS POR LA APLICACION
% ----------------------------------------------------------------------------

% Consultar sintomas de un caso.
consultar_sintomas(Caso) :-
    forall(hay_sintoma(Caso, S), format('- ~w~n', [S])).

% Consultar antecedentes.
consultar_antecedentes(Caso) :-
    forall(antecedente(Caso, Tipo, Valor),
           format('- ~w: ~w~n', [Tipo, Valor])).

% Consultar enfermedades compatibles.
consultar_compatibles(Caso) :-
    forall(enfermedad_compatible(Caso, E),
           format('- ~w~n', [E])).

% Consultar diagnosticos descartados.
consultar_descartados(Caso) :-
    forall(diagnostico_descartado(Caso, E, R),
           format('- ~w descartado por ~w~n', [E, R])).

% Consultar explicacion de cada candidata.
consultar_explicaciones(Caso) :-
    forall(
        enfermedad_candidata(Caso, E),
        (
            (explicacion_diagnostico(Caso, E, Exp) ->
                format('~w: ~w~n', [E, Exp])
            ;
                format('~w: sin evidencia suficiente~n', [E])
            )
        )
    ).

% Catalogo completo.
mostrar_catalogo :-
    writeln('CATALOGO DE MEDICAMENTOS'),
    forall(
        medicamento(Id, Principio, Indicacion, Grupo),
        format('- ~w | principio activo: ~w | indicacion: ~w | grupo: ~w~n',
               [Id, Principio, Indicacion, Grupo])
    ).

% Muestra las enfermedades y sus evidencias caracteristicas.
mostrar_conocimiento_enfermedad(Enfermedad) :-
    format('ENFERMEDAD: ~w~n', [Enfermedad]),
    findall(S, sintoma_caracteristico(Enfermedad, S), Sintomas),
    format('Sintomas: ~w~n', [Sintomas]),
    findall(S, signo_caracteristico(Enfermedad, S), Signos),
    format('Signos: ~w~n', [Signos]),
    findall(P-R, prueba_caracteristica(Enfermedad, P, R), Pruebas),
    format('Pruebas: ~w~n', [Pruebas]),
    findall(F, criterio_riesgo(Enfermedad, F), Riesgos),
    format('Factores de riesgo: ~w~n', [Riesgos]).

% ----------------------------------------------------------------------------

% ----------------------------------------------------------------------------
% 24. EXTENSIONES PARA LA FARMACIA (PY2)
% ----------------------------------------------------------------------------

% Enfermedades que conoce la base (todas las que tienen perfil).
enfermedad_conocida(E) :-
    setof(X, S^sintoma_caracteristico(X, S), L),
    member(E, L).

% PY2: contraindicaciones adicionales (AINE en embarazo, aspirina y gastritis).
contraindicacion(ibuprofeno, embarazo_sin_valoracion).
contraindicacion(aspirina, embarazo_sin_valoracion).
contraindicacion(aspirina, gastritis_cronica).

% PY2: sospecha de dengue. Se activa si el usuario pidió el diagnóstico
% "dengue" o si el puntaje de dengue es medio o alto. Es conservadora:
% ante la duda no se sugiere ibuprofeno ni aspirina.
condicion_del_caso(Caso, sospecha_dengue) :-
    sospecha_clinica(Caso, dengue), !.
condicion_del_caso(Caso, sospecha_dengue) :-
    enfermedad_candidata(Caso, dengue),
    diagnostico_elegible(Caso, dengue),
    puntaje_diagnostico(Caso, dengue, P),
    P >= 4, !.

% PY2: alergia directa al medicamento, a su principio activo o a su grupo
% (por ejemplo "aine" o "ibuprofeno").
medicamento_no_seguro(Caso, Medicamento, alergia(Al)) :-
    paciente_de_caso(Caso, Paciente),
    alergia(Paciente, Al),
    Al \= ninguna,
    medicamento(Medicamento, Principio, _, Grupo),
    ( Al == Medicamento ; Al == Principio ; Al == Grupo ),
    !.

% PY2: a dónde referir cada signo de alarma (médico o emergencias).
destino_alarma(dificultad_respiratoria, emergencias).
destino_alarma(dolor_toracico, emergencias).
destino_alarma(confusion, emergencias).
destino_alarma(desmayo, emergencias).
destino_alarma(sangrado, emergencias).
destino_alarma(dolor_abdominal_intenso, medico).
destino_alarma(vomitos_persistentes, medico).
destino_alarma(deshidratacion_severa, medico).

% PY2: gravedad y explicación de cada interacción.
gravedad_interaccion(aumenta_riesgo_efectos_adversos, moderada).
gravedad_interaccion(requiere_revision_por_gastritis, leve).
gravedad_interaccion(requiere_revision_de_riesgo_cardiaco, grave).
gravedad_interaccion(requiere_revision_profesional, moderada).
gravedad_interaccion(puede_aumentar_sedacion, moderada).

explicacion_interaccion(aumenta_riesgo_efectos_adversos,
    'Dos antiinflamatorios (AINE) juntos aumentan el riesgo de efectos adversos, sobre todo gástricos y renales.').
explicacion_interaccion(requiere_revision_por_gastritis,
    'Pueden usarse con vigilancia, pero conviene revisar el caso si el paciente tiene gastritis.').
explicacion_interaccion(requiere_revision_de_riesgo_cardiaco,
    'La combinación puede afectar el ritmo del corazón; requiere revisión de un profesional.').
explicacion_interaccion(requiere_revision_profesional,
    'La combinación requiere revisión de un profesional antes de usarse.').
explicacion_interaccion(puede_aumentar_sedacion,
    'Con un sedante puede aumentar la somnolencia; evitar manejar o usar maquinaria.').

% PY2: medicamentos que según el catálogo requieren receta.
requiere_receta(amoxicilina).
requiere_receta(azitromicina).
requiere_receta(metronidazol).
requiere_receta(ondansetron).
requiere_receta(salbutamol).

% PY2: dosis de referencia del catálogo (adultos, etiqueta de venta libre).
% Solo hay dosis para medicamentos de venta libre con dosis de etiqueta
% estándar. Para el resto NO se inventa una dosis: falta de dato = no disponible.
dosis_referencia(paracetamol,
    'Adultos: 500 a 1000 mg cada 6 a 8 horas; máximo 3000 mg al día (tabletas de 500 mg).').
dosis_referencia(ibuprofeno,
    'Adultos: 400 mg cada 8 horas con alimentos; máximo 1200 mg al día sin indicación médica.').
dosis_referencia(loratadina, 'Adultos: 10 mg una vez al día.').
dosis_referencia(cetirizina, 'Adultos: 10 mg una vez al día.').
dosis_referencia(omeprazol,
    'Adultos: 20 mg una vez al día antes del desayuno; si persiste más de 14 días, consultar.').
dosis_referencia(sales_rehidratacion,
    'Disolver un sobre en 1 litro de agua potable y tomar a sorbos, según las instrucciones del sobre.').

% PY2: sinónimos de lo que escribe el usuario (ya sin acentos ni espacios).
sinonimo_termino(dolor_de_cuerpo, dolor_muscular).
sinonimo_termino(dolor_corporal, dolor_muscular).
sinonimo_termino(malestar_corporal, dolor_muscular).
sinonimo_termino(mialgia, dolor_muscular).
sinonimo_termino(dolores_musculares, dolor_muscular).
sinonimo_termino(dolor_de_cabeza, cefalea).
sinonimo_termino(jaqueca, cefalea).
sinonimo_termino(fatiga, cansancio).
sinonimo_termino(malestar_general, cansancio).
sinonimo_termino(debilidad, cansancio).
sinonimo_termino(dolor_de_garganta, dolor_garganta).
sinonimo_termino(garganta_irritada, dolor_garganta).
sinonimo_termino(congestion, congestion_nasal).
sinonimo_termino(nariz_tapada, congestion_nasal).
sinonimo_termino(tos, tos_seca).
sinonimo_termino(tos_con_flema, tos_productiva).
sinonimo_termino(flema, tos_productiva).
sinonimo_termino(vomito, vomitos).
sinonimo_termino(nausea, nauseas).
sinonimo_termino(dolor_de_estomago, dolor_abdominal).
sinonimo_termino(dolor_de_barriga, dolor_abdominal).
sinonimo_termino(dolor_de_estomago_intenso, dolor_abdominal_intenso).
sinonimo_termino(dolor_detras_de_los_ojos, dolor_retroocular).
sinonimo_termino(sarpullido, erupcion_cutanea).
sinonimo_termino(salpullido, erupcion_cutanea).
sinonimo_termino(ronchas, erupcion_cutanea).
sinonimo_termino(fiebre_alta, fiebre).
sinonimo_termino(calentura, fiebre).
sinonimo_termino(falta_de_apetito, perdida_apetito).
sinonimo_termino(perdida_de_apetito, perdida_apetito).
sinonimo_termino(picazon_de_nariz, picazon_nasal).
sinonimo_termino(falta_de_aire, dificultad_respiratoria).
sinonimo_termino(ahogo, dificultad_respiratoria).
sinonimo_termino(dificultad_para_respirar, dificultad_respiratoria).
sinonimo_termino(dolor_de_pecho, dolor_toracico).
sinonimo_termino(dolor_en_el_pecho, dolor_toracico).
sinonimo_termino(desmayos, desmayo).
sinonimo_termino(perdida_de_conocimiento, desmayo).
sinonimo_termino(desorientacion, confusion).
sinonimo_termino(sangrado_abundante, sangrado).
sinonimo_termino(hemorragia, sangrado).
sinonimo_termino(vomitos_continuos, vomitos_persistentes).

% PY2: sinónimos de medicamentos (nombres comerciales y nombres locales).
sinonimo_med(acetaminofen, paracetamol).
sinonimo_med(tylenol, paracetamol).
sinonimo_med(panadol, paracetamol).
sinonimo_med(acido_acetilsalicilico, aspirina).
sinonimo_med(aas, aspirina).
sinonimo_med(advil, ibuprofeno).
sinonimo_med(motrin, ibuprofeno).
sinonimo_med(suero_oral, sales_rehidratacion).
sinonimo_med(suero, sales_rehidratacion).
sinonimo_med(sales_de_rehidratacion_oral, sales_rehidratacion).
sinonimo_med(sales_de_rehidratacion, sales_rehidratacion).
sinonimo_med(jarabe_para_la_tos, dextrometorfano).
sinonimo_med(claritin, loratadina).
sinonimo_med(zyrtec, cetirizina).
sinonimo_med(zofran, ondansetron).
sinonimo_med(ventolin, salbutamol).
sinonimo_med(flagyl, metronidazol).
sinonimo_med(zithromax, azitromicina).
sinonimo_med(amoxil, amoxicilina).
sinonimo_med(solucion_salina, salina_nasal).

% PY2: sedantes (clase usada por la tabla de interacciones).
clase_sedante(diazepam).
clase_sedante(alprazolam).
clase_sedante(lorazepam).
clase_sedante(clonazepam).
clase_sedante(zolpidem).
clase_sedante(fenobarbital).

% PY2: sinónimos de alergias (clase de la alergia).
sinonimo_alergia(penicilinas, penicilina).
sinonimo_alergia(amoxicilina, penicilina).
sinonimo_alergia(ampicilina, penicilina).
sinonimo_alergia(macrolido, macrolidos).
sinonimo_alergia(azitromicina, macrolidos).
sinonimo_alergia(eritromicina, macrolidos).
sinonimo_alergia(aines, aine).
sinonimo_alergia(antiinflamatorios, aine).
sinonimo_alergia(acetaminofen, paracetamol).
sinonimo_alergia(sulfa, sulfas).
sinonimo_alergia(sulfonamidas, sulfas).
