/* tslint:disable */
/* eslint-disable */
/**
* @param {Int32Array} board
* @param {number} x
* @param {number} y
* @returns {Check}
*/
export function init_obj(board: Int32Array, x: number, y: number): Check;
/**
* @param {Check} c
* @returns {boolean}
*/
export function check_win(c: Check): boolean;
/**
* @param {Check} c
* @returns {boolean}
*/
export function check_33(c: Check): boolean;
/**
* @param {Check} c
* @returns {boolean}
*/
export function check_44(c: Check): boolean;
/**
* @param {Check} c
* @returns {boolean}
*/
export function check_overline(c: Check): boolean;
/**
* @param {Check} c
* @returns {boolean}
*/
export function is_forbidden(c: Check): boolean;
/**
*/
export class Check {
  free(): void;
}

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
  readonly memory: WebAssembly.Memory;
  readonly __wbg_check_free: (a: number, b: number) => void;
  readonly check_33: (a: number, b: number) => void;
  readonly check_44: (a: number, b: number) => void;
  readonly check_overline: (a: number, b: number) => void;
  readonly check_win: (a: number, b: number) => void;
  readonly init_obj: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly is_forbidden: (a: number, b: number) => void;
  readonly __wbindgen_add_to_stack_pointer: (a: number) => number;
  readonly __wbindgen_malloc: (a: number, b: number) => number;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;
/**
* Instantiates the given `module`, which can either be bytes or
* a precompiled `WebAssembly.Module`.
*
* @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
*
* @returns {InitOutput}
*/
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
* If `module_or_path` is {RequestInfo} or {URL}, makes a request and
* for everything else, calls `WebAssembly.instantiate` directly.
*
* @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
*
* @returns {Promise<InitOutput>}
*/
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
