import type { SessionView } from "../lib/api-types";
import { Formula, Fraction } from "./MathText";

const HIDDEN = ["word_equation", "number_conversion", "exponent_numeric", "function_domain", "rational_simplify",
  "rational_equation", "linear_substitution", "linear_function_sign", "quadratic_sign", "log_value",
  "exp_log_equation", "vieta", "slope_intercept"];
export const showsFormula = (problem: SessionView["problem"]) => !("task" in problem) || !HIDDEN.includes(problem.task.kind);

export function ProblemFormula({ problem }: { problem: SessionView["problem"] }) {
  if (!("task" in problem)) return null;
  const { kind, expression, variable_value } = problem.task;
  // Only display given quantities. Never derive the equation of a word problem,
  // factorization, solution, excluded values or any other requested answer.
  if (HIDDEN.includes(kind)) return null;
  if (kind === "rational_operation") {
    const [operation, ...fractions] = expression.split(";").map(s => s.trim());
    if (!/^[+\-*/]$/.test(operation) || fractions.length !== 2 || fractions.some(f => f.split("|").length !== 2)) return null;
    const [first, second] = fractions.map(f => f.split("|").map(s => s.trim()));
    const symbol = ({ "+": "+", "-": "−", "*": "×", "/": "÷" })[operation];
    return <div className="problem-formula" role="group" aria-label="Biểu thức phân thức trong đề"><div className="rational-expression"><Fraction numerator={first[0]} denominator={first[1]} /><span className="rational-continuation"><span>{symbol}</span><Fraction numerator={second[0]} denominator={second[1]} /></span></div></div>;
  }
  return <div className="problem-formula" aria-label="Biểu thức trong đề"><Formula value={expression} />
    {kind === "evaluate" && variable_value && <span> với <Formula value={`x=${variable_value}`} /></span>}
  </div>;
}
