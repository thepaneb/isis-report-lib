//! Fast XLSX writer for the simple table path of `isis_report_lib.export`.
//!
//! This is a spike: Python still prepares the cell values (formatting, masks,
//! formula guarding), and Rust does the workbook writing with
//! `rust_xlsxwriter`. Charts and data bars stay on the openpyxl fallback.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyAnyMethods, PyBool, PyDict, PyInt, PyList};
use rust_xlsxwriter::{Color, Format, FormatAlign, FormatBorder, Workbook, XlsxError};

/// One cell value crossing the Python/Rust boundary.
enum Cell {
    Empty,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
}

impl Cell {
    fn text_len(&self) -> usize {
        match self {
            Cell::Empty => 0,
            Cell::Bool(true) => "True".chars().count(),
            Cell::Bool(false) => "False".chars().count(),
            Cell::Int(value) => value.to_string().chars().count(),
            Cell::Float(value) => value.to_string().chars().count(),
            Cell::Str(value) => value.chars().count(),
        }
    }
}

fn cell_from(ob: &Bound<'_, PyAny>) -> PyResult<Cell> {
    if ob.is_none() {
        return Ok(Cell::Empty);
    }
    if ob.is_instance_of::<PyBool>() {
        return Ok(Cell::Bool(ob.extract()?));
    }
    if ob.is_instance_of::<PyInt>() {
        return ob
            .extract::<i64>()
            .map(Cell::Int)
            .map_err(|_| PyValueError::new_err("XLSX integer value is out of the 64-bit range"));
    }
    if let Ok(value) = ob.extract::<f64>() {
        return Ok(Cell::Float(value));
    }
    if let Ok(value) = ob.extract::<String>() {
        return Ok(Cell::Str(value));
    }
    Err(PyValueError::new_err(
        "unsupported XLSX cell value (expected None, bool, int, float or str)",
    ))
}

struct SheetSpec {
    name: String,
    title: Option<String>,
    sub_title: Option<String>,
    header: Vec<String>,
    rows: Vec<Vec<Cell>>,
    total_rows: Vec<bool>,
    number_formats: Vec<Option<String>>,
    repeat_header: bool,
    freeze_header: bool,
    auto_filter: bool,
    width_min: u32,
    width_max: u32,
}

fn opt_string(dict: &Bound<'_, PyDict>, key: &str) -> PyResult<Option<String>> {
    match dict.get_item(key)? {
        Some(value) if !value.is_none() => Ok(Some(value.extract()?)),
        _ => Ok(None),
    }
}

fn flag(dict: &Bound<'_, PyDict>, key: &str) -> PyResult<bool> {
    match dict.get_item(key)? {
        Some(value) if !value.is_none() => value.extract(),
        _ => Ok(false),
    }
}

fn string_list(dict: &Bound<'_, PyDict>, key: &str) -> PyResult<Vec<String>> {
    match dict.get_item(key)? {
        Some(value) if !value.is_none() => value.extract(),
        _ => Ok(Vec::new()),
    }
}

fn rows_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<Vec<Cell>>> {
    let mut rows = Vec::new();
    let Some(value) = dict.get_item("rows")? else {
        return Ok(rows);
    };
    if value.is_none() {
        return Ok(rows);
    }
    let list = value.cast::<PyList>()?;
    rows.reserve(list.len());
    for row in list.iter() {
        let row = row.cast::<PyList>()?;
        let mut cells = Vec::with_capacity(row.len());
        for cell in row.iter() {
            cells.push(cell_from(&cell)?);
        }
        rows.push(cells);
    }
    Ok(rows)
}

fn number_formats_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<Option<String>>> {
    let Some(value) = dict.get_item("number_formats")? else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let list = value.cast::<PyList>()?;
    let mut formats = Vec::with_capacity(list.len());
    for item in list.iter() {
        formats.push(if item.is_none() {
            None
        } else {
            Some(item.extract()?)
        });
    }
    Ok(formats)
}

fn parse_sheets(sheets: &Bound<'_, PyList>) -> PyResult<Vec<SheetSpec>> {
    let mut specs = Vec::with_capacity(sheets.len());
    for sheet in sheets.iter() {
        let dict = sheet.cast::<PyDict>()?;
        specs.push(SheetSpec {
            name: opt_string(dict, "name")?.unwrap_or_else(|| "Sheet".to_string()),
            title: opt_string(dict, "title")?,
            sub_title: opt_string(dict, "sub_title")?,
            header: string_list(dict, "header")?,
            rows: rows_from(dict)?,
            total_rows: match dict.get_item("total_rows")? {
                Some(value) if !value.is_none() => value.extract()?,
                _ => Vec::new(),
            },
            number_formats: number_formats_from(dict)?,
            repeat_header: flag(dict, "repeat_header")?,
            freeze_header: flag(dict, "freeze_header")?,
            auto_filter: flag(dict, "auto_filter")?,
            width_min: dict
                .get_item("width_min")?
                .and_then(|value| value.extract().ok())
                .unwrap_or(10),
            width_max: dict
                .get_item("width_max")?
                .and_then(|value| value.extract().ok())
                .unwrap_or(50),
        });
    }
    Ok(specs)
}

fn column_format(base: &Format, number_format: Option<&String>) -> Format {
    let format = base.clone();
    match number_format {
        Some(number_format) => format.set_num_format(number_format),
        None => format,
    }
}

fn write_sheets(specs: &[SheetSpec]) -> Result<Vec<u8>, XlsxError> {
    let title_format = Format::new().set_bold().set_font_size(14);
    let header_format = Format::new()
        .set_bold()
        .set_font_color(Color::White)
        .set_background_color(Color::RGB(0x0A2F46))
        .set_align(FormatAlign::VerticalCenter);
    let base_format = Format::new().set_align(FormatAlign::VerticalCenter);
    let total_format = Format::new()
        .set_bold()
        .set_border_top(FormatBorder::Thin)
        .set_align(FormatAlign::VerticalCenter);

    let mut workbook = Workbook::new();
    for spec in specs {
        let worksheet = workbook.add_worksheet();
        worksheet.set_name(&spec.name)?;
        let columns = spec
            .header
            .len()
            .max(spec.number_formats.len())
            .max(spec.rows.iter().map(Vec::len).max().unwrap_or(0));
        let normal: Vec<Format> = (0..columns)
            .map(|col| column_format(&base_format, spec.number_formats.get(col).and_then(Option::as_ref)))
            .collect();
        let totals: Vec<Format> = (0..columns)
            .map(|col| column_format(&total_format, spec.number_formats.get(col).and_then(Option::as_ref)))
            .collect();

        let mut row: u32 = 0;
        if let Some(title) = &spec.title {
            worksheet.write_string_with_format(row, 0, title, &title_format)?;
            row += 1;
        }
        if let Some(sub_title) = &spec.sub_title {
            worksheet.write_string_with_format(row, 0, sub_title, &base_format)?;
            row += 1;
        }
        let header_row = row;
        let mut widths: Vec<usize> = vec![0; columns];
        for (col, text) in spec.header.iter().enumerate() {
            worksheet.write_string_with_format(row, col as u16, text, &header_format)?;
            widths[col] = text.chars().count();
        }
        if !spec.header.is_empty() {
            row += 1;
        }
        for (index, values) in spec.rows.iter().enumerate() {
            let is_total = spec.total_rows.get(index).copied().unwrap_or(false);
            for (col, cell) in values.iter().enumerate() {
                let format = if is_total { &totals[col] } else { &normal[col] };
                let column = col as u16;
                match cell {
                    Cell::Empty => {}
                    Cell::Bool(value) => {
                        worksheet.write_boolean_with_format(row, column, *value, format)?;
                    }
                    Cell::Int(value) => {
                        worksheet.write_number_with_format(row, column, *value as f64, format)?;
                    }
                    Cell::Float(value) => {
                        worksheet.write_number_with_format(row, column, *value, format)?;
                    }
                    Cell::Str(value) => {
                        worksheet.write_string_with_format(row, column, value, format)?;
                    }
                }
                widths[col] = widths[col].max(cell.text_len());
            }
            row += 1;
        }
        for (col, width) in widths.iter().enumerate() {
            let width = (*width as u32 + 2).clamp(spec.width_min, spec.width_max);
            worksheet.set_column_width(col as u16, width)?;
        }
        if !spec.header.is_empty() {
            if spec.repeat_header {
                worksheet.set_repeat_rows(header_row, header_row)?;
            }
            if spec.freeze_header {
                worksheet.set_freeze_panes(header_row + 1, 0)?;
            }
            if spec.auto_filter {
                worksheet.autofilter(header_row, 0, header_row, columns.saturating_sub(1) as u16)?;
            }
        }
    }
    workbook.save_to_buffer()
}

#[pyfunction]
fn write_workbook(sheets: &Bound<'_, PyList>) -> PyResult<Vec<u8>> {
    let specs = parse_sheets(sheets)?;
    write_sheets(&specs).map_err(|error| PyValueError::new_err(format!("XLSX write failed: {error}")))
}

#[pymodule]
fn _xlsx_core(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(write_workbook, module)?)?;
    Ok(())
}
