import { describe, expect, it } from 'vitest';
import { errorMessage } from '../src/api/errors';
import { canExport, homeFor, pagesFor, ROLES } from '../src/auth/roles';
import { cell, toCsv } from '../src/utils/csv';
import { periodRange } from '../src/utils/format';
import { passwordProblem } from '../src/utils/password';
import { riskLevel, worstRisk } from '../src/utils/risk';

describe('CSV export', () => {
  it('neutralises spreadsheet formulas but keeps negative numbers', () => {
    expect(cell('=HYPERLINK("x")')).toBe('"\'=HYPERLINK(""x"")"');
    expect(cell('@SUM(A1)')).toBe("'@SUM(A1)");
    expect(cell(-3200.5)).toBe('-3200.5');
    expect(cell('-3200.500')).toBe('-3200.500');
  });
  it('quotes separators', () => {
    expect(toCsv(['a'], [{ a: 'x;y' }])).toBe('\ufeffa\r\n"x;y"');
  });
});

describe('periods are relative to the last month with data', () => {
  it('handles year boundaries and leap years', () => {
    expect(periodRange('month', '2024-02')).toEqual({ date_from: '2024-02-01', date_to: '2024-02-29' });
    expect(periodRange('12m', '2026-10')).toEqual({ date_from: '2025-11-01', date_to: '2026-10-31' });
    expect(periodRange('all', '2026-10')).toEqual({});
  });
});

describe('role menus', () => {
  const paths = (role) => pagesFor(role).map((p) => p.path);
  it('keeps the platform admin away from financial pages', () => {
    expect(paths(ROLES.PLATFORM)).toEqual(['/plateforme/entreprises', '/plateforme/journal']);
    expect(homeFor(ROLES.PLATFORM)).toBe('/plateforme/entreprises');
  });
  it('gives the accountant no assistant, users or export', () => {
    expect(paths(ROLES.ACCOUNTANT)).not.toContain('/assistant');
    expect(paths(ROLES.ACCOUNTANT)).not.toContain('/utilisateurs');
    expect(canExport(ROLES.ACCOUNTANT)).toBe(false);
  });
});

describe('validation and errors', () => {
  it('mirrors the backend password rules', () => {
    expect(passwordProblem('abcdefgh')).toBeTruthy();
    expect(passwordProblem('abc12')).toBeTruthy();
    expect(passwordProblem('Test1234!')).toBeNull();
  });
  it('translates API errors', () => {
    expect(errorMessage(400, 'Missing required column(s): libelle')).toBe('Colonnes obligatoires absentes : libelle');
    expect(errorMessage(422, [{ loc: ['body', 'iban'] }])).toContain('iban');
  });
});

describe('cash-strain risk', () => {
  it('grades one horizon', () => {
    expect(riskLevel({ balance: 500, low: 100 }).level).toBe('low');
    expect(riskLevel({ balance: 500, low: -1 }).level).toBe('medium');
    expect(riskLevel({ balance: -1, low: -100 }).level).toBe('high');
  });
  it('reports the worst horizon, earliest first', () => {
    const worst = worstRisk([
      { days: 30, balance: 10, low: 5 },
      { days: 60, balance: 10, low: -5 },
      { days: 90, balance: 10, low: -9 },
    ]);
    expect(worst).toMatchObject({ level: 'medium', days: 60 });
  });
});