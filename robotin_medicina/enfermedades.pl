% Robotin - modulo Medicina

:- encoding(utf8).

:- discontiguous sintoma_caracteristico/2.
:- discontiguous prueba_caracteristica/3.
:- discontiguous signo_caracteristico/2.
:- discontiguous criterio_riesgo/2.
:- discontiguous enfermedad_asociada/2.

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
% 9. ENFERMEDADES ASOCIADAS Y SIGNOS DE ALARMA
% ----------------------------------------------------------------------------

enfermedad_asociada(dengue, deshidratacion).
enfermedad_asociada(dengue, dengue_con_signos_de_alarma).
enfermedad_asociada(gastroenteritis_viral, deshidratacion).
enfermedad_asociada(intoxicacion_alimentaria, deshidratacion).
enfermedad_asociada(asma, broncoespasmo).
enfermedad_asociada(bronquitis, broncoespasmo).
enfermedad_asociada(sinusitis, infeccion_secundaria).

