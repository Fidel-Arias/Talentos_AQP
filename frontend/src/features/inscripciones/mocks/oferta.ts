// Datos simulados para desarrollar sin el backend de VG-8.
// Siguen la carga inicial del diseño de datos (§8.1): 2 sedes, 4 categorías, 3 niveles,
// las franjas de la mañana y la de la tarde (solo Don Bosco, E-02). Los cupos son de ejemplo.
import type { Oferta } from '../tipos'

export function ofertaSimulada(): Oferta {
  const oferta: Oferta = {
    periodo: {
      nombre: '2027',
      fecha_inicio_clases: '2027-01-04',
      fecha_corte_edad: '2027-03-01',
      minutos_reserva: 2880,
      inscripciones_abiertas: true,
    },
    tarifas: { matricula: 3500, mensual: 17500, semestral: null, anual: null, uniforme: 9000 },
    sedes: [
      { id: 1, nombre: 'Don Bosco', direccion: null },
      { id: 2, nombre: 'Cayma', direccion: null },
    ],
    categorias: [
      {
        id: 1,
        nombre: 'Señoritas 13–17',
        edad_min: 13,
        edad_max: 17,
        sexo: 'F',
        edad_min_femenino: null,
      },
      { id: 2, nombre: 'Niños 6–9', edad_min: 6, edad_max: 9, sexo: null, edad_min_femenino: null },
      {
        id: 3,
        nombre: 'Niños 10–12',
        edad_min: 10,
        edad_max: 12,
        sexo: null,
        edad_min_femenino: null,
      },
      {
        id: 4,
        nombre: 'Niños 6–11',
        edad_min: 6,
        edad_max: 11,
        sexo: null,
        edad_min_femenino: null,
      },
      // La noche (VG-38, migración fed33b58f06b): varones de toda edad y damas desde 18.
      {
        id: 5,
        nombre: 'Varones y damas mayores',
        edad_min: 6,
        edad_max: 99,
        sexo: null,
        edad_min_femenino: 18,
      },
    ],
    niveles: [
      {
        id: 1,
        nombre: 'Básico',
        orden: 1,
        dias: { codigo: 'MJS', nombre: 'Martes, jueves y sábado' },
      },
      {
        id: 2,
        nombre: 'Intermedio',
        orden: 2,
        dias: { codigo: 'MJS', nombre: 'Martes, jueves y sábado' },
      },
      {
        id: 3,
        nombre: 'Avanzado',
        orden: 3,
        dias: { codigo: 'LMV', nombre: 'Lunes, miércoles y viernes' },
      },
    ],
    franjas: [
      {
        id: 1,
        sede_id: 1,
        categoria_id: 1,
        hora_inicio: '08:00',
        hora_fin: '09:30',
        turno: 'manana',
        cupos_libres: 12,
        horarios: [],
      },
      {
        id: 2,
        sede_id: 1,
        categoria_id: 2,
        hora_inicio: '09:30',
        hora_fin: '11:00',
        turno: 'manana',
        cupos_libres: 0,
        horarios: [],
      },
      {
        id: 3,
        sede_id: 1,
        categoria_id: 3,
        hora_inicio: '11:00',
        hora_fin: '12:30',
        turno: 'manana',
        cupos_libres: 25,
        horarios: [],
      },
      {
        id: 4,
        sede_id: 2,
        categoria_id: 1,
        hora_inicio: '08:00',
        hora_fin: '09:30',
        turno: 'manana',
        cupos_libres: 3,
        horarios: [],
      },
      {
        id: 5,
        sede_id: 2,
        categoria_id: 2,
        hora_inicio: '09:30',
        hora_fin: '11:00',
        turno: 'manana',
        cupos_libres: 40,
        horarios: [],
      },
      {
        id: 6,
        sede_id: 2,
        categoria_id: 3,
        hora_inicio: '11:00',
        hora_fin: '12:30',
        turno: 'manana',
        cupos_libres: 18,
        horarios: [],
      },
      {
        id: 7,
        sede_id: 1,
        categoria_id: 4,
        hora_inicio: '13:30',
        hora_fin: '15:00',
        turno: 'tarde',
        cupos_libres: 120,
        horarios: [],
      },
      {
        id: 8,
        sede_id: 1,
        categoria_id: 5,
        hora_inicio: '18:00',
        hora_fin: '19:30',
        turno: 'noche',
        cupos_libres: 120,
        horarios: [],
      },
    ],
  }
  // Cada franja con sus dos grupos de días; el cupo de ejemplo se reparte entre ambos.
  for (const f of oferta.franjas) {
    f.horarios = [
      {
        id: f.id * 10 + 1,
        dias: { codigo: 'LMV', nombre: 'Lunes, miércoles y viernes' },
        cupos_libres: Math.ceil(f.cupos_libres / 2),
      },
      {
        id: f.id * 10 + 2,
        dias: { codigo: 'MJS', nombre: 'Martes, jueves y sábado' },
        cupos_libres: Math.floor(f.cupos_libres / 2),
      },
    ]
  }
  return oferta
}
