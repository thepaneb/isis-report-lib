//! Fast XLSX writer for the simple table path of `isis_report_lib.export`.
//!
//! This is a spike: Python still prepares the cell values (formatting, masks,
//! formula guarding), and Rust does the workbook writing with
//! `rust_xlsxwriter`. Charts and data bars stay on the openpyxl fallback.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyAnyMethods, PyBool, PyDict, PyInt, PyList};
use rust_xlsxwriter::{
    Color, ConditionalFormatDataBar, ConditionalFormatType, DocProperties, ExcelDateTime, Format, FormatAlign, FormatBorder,
    Workbook, XlsxError,
};

/// One cell value crossing the Python/Rust boundary.
enum Cell {
    Empty,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
    Date {
        year: u16,
        month: u8,
        day: u8,
        time: Option<(u16, u8, f64)>,
    },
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
            Cell::Date { time, .. } => {
                if time.is_some() {
                    19
                } else {
                    10
                }
            }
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
    let type_name = ob.get_type().name()?;
    if type_name == "date" || type_name == "datetime" {
        let year: u16 = ob.getattr("year")?.extract()?;
        let month: u8 = ob.getattr("month")?.extract()?;
        let day: u8 = ob.getattr("day")?.extract()?;
        let time = if type_name == "datetime" {
            Some((
                ob.getattr("hour")?.extract()?,
                ob.getattr("minute")?.extract()?,
                ob.getattr("second")?.extract::<f64>()?,
            ))
        } else {
            None
        };
        return Ok(Cell::Date { year, month, day, time });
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
        "unsupported XLSX cell value (expected None, bool, int, float, str or date)",
    ))
}

struct CellStyle {
    color: Option<u32>,
    background: Option<u32>,
    bold: bool,
    italic: bool,
}

struct DataBar {
    column: usize,
    first_row: usize,
    last_row: usize,
    min: f64,
    max: f64,
}

struct SheetSpec {
    name: String,
    title: Option<String>,
    sub_title: Option<String>,
    header: Vec<String>,
    rows: Vec<Vec<Cell>>,
    total_rows: Vec<bool>,
    number_formats: Vec<Option<String>>,
    cell_formats: Vec<(usize, usize, String)>,
    cell_styles: Vec<CellStyle>,
    style_overrides: Vec<(usize, usize, usize)>,
    data_bars: Vec<DataBar>,
    repeat_header: bool,
    freeze_header: bool,
    auto_filter: bool,
    width_mins: Vec<u32>,
    width_maxes: Vec<u32>,
    width_specs: Vec<Option<String>>,
    spanners: Vec<(usize, usize, String)>,
    footer: Option<String>,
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

fn u32_list(dict: &Bound<'_, PyDict>, key: &str) -> PyResult<Vec<u32>> {
    match dict.get_item(key)? {
        Some(value) if !value.is_none() => value.extract(),
        _ => Ok(Vec::new()),
    }
}

fn cell_formats_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<(usize, usize, String)>> {
    let Some(value) = dict.get_item("cell_formats")? else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let list = value.cast::<PyList>()?;
    let mut formats = Vec::with_capacity(list.len());
    for item in list.iter() {
        let entry = item.cast::<PyList>()?;
        if entry.len() != 3 {
            return Err(PyValueError::new_err("XLSX cell_formats entries must be [row, column, format]"));
        }
        formats.push((entry.get_item(0)?.extract()?, entry.get_item(1)?.extract()?, entry.get_item(2)?.extract()?));
    }
    Ok(formats)
}

fn cell_styles_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<CellStyle>> {
    let Some(value) = dict.get_item("cell_styles")? else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let list = value.cast::<PyList>()?;
    let mut styles = Vec::with_capacity(list.len());
    for item in list.iter() {
        let entry = item.cast::<PyDict>()?;
        let color = opt_string(entry, "color")?
            .and_then(|text| u32::from_str_radix(text.trim_start_matches('#'), 16).ok());
        let background = opt_string(entry, "background")?
            .and_then(|text| u32::from_str_radix(text.trim_start_matches('#'), 16).ok());
        styles.push(CellStyle {
            color,
            background,
            bold: flag(entry, "bold")?,
            italic: flag(entry, "italic")?,
        });
    }
    Ok(styles)
}

fn style_overrides_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<(usize, usize, usize)>> {
    let Some(value) = dict.get_item("style_overrides")? else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let list = value.cast::<PyList>()?;
    let mut overrides = Vec::with_capacity(list.len());
    for item in list.iter() {
        let entry = item.cast::<PyList>()?;
        if entry.len() != 3 {
            return Err(PyValueError::new_err("XLSX style_overrides entries must be [row, column, style]"));
        }
        overrides.push((entry.get_item(0)?.extract()?, entry.get_item(1)?.extract()?, entry.get_item(2)?.extract()?));
    }
    Ok(overrides)
}

fn data_bars_from(dict: &Bound<'_, PyDict>) -> PyResult<Vec<DataBar>> {
    let Some(value) = dict.get_item("data_bars")? else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let list = value.cast::<PyList>()?;
    let mut bars = Vec::with_capacity(list.len());
    for item in list.iter() {
        let entry = item.cast::<PyList>()?;
        if entry.len() != 5 {
            return Err(PyValueError::new_err("XLSX data_bars entries must be [column, first_row, last_row, min, max]"));
        }
        bars.push(DataBar {
            column: entry.get_item(0)?.extract()?,
            first_row: entry.get_item(1)?.extract()?,
            last_row: entry.get_item(2)?.extract()?,
            min: entry.get_item(3)?.extract()?,
            max: entry.get_item(4)?.extract()?,
        });
    }
    Ok(bars)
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
            cell_formats: cell_formats_from(dict)?,
            cell_styles: cell_styles_from(dict)?,
            style_overrides: style_overrides_from(dict)?,
            data_bars: data_bars_from(dict)?,
            repeat_header: flag(dict, "repeat_header")?,
            freeze_header: flag(dict, "freeze_header")?,
            auto_filter: flag(dict, "auto_filter")?,
            width_mins: u32_list(dict, "width_mins")?,
            width_maxes: u32_list(dict, "width_maxes")?,
            width_specs: match dict.get_item("width_specs")? {
                Some(value) if !value.is_none() => value
                    .cast::<PyList>()?
                    .iter()
                    .map(|item| if item.is_none() { Ok(None) } else { Ok(Some(item.extract()?)) })
                    .collect::<PyResult<Vec<Option<String>>>>()?,
                _ => Vec::new(),
            },
            spanners: match dict.get_item("spanners")? {
                Some(value) if !value.is_none() => {
                    let mut entries = Vec::new();
                    for item in value.cast::<PyList>()?.iter() {
                        let entry = item.cast::<PyList>()?;
                        if entry.len() != 3 {
                            return Err(PyValueError::new_err("XLSX spanners entries must be [start, span, label]"));
                        }
                        entries.push((entry.get_item(0)?.extract()?, entry.get_item(1)?.extract()?, entry.get_item(2)?.extract()?));
                    }
                    entries
                }
                _ => Vec::new(),
            },
            footer: opt_string(dict, "footer")?,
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

fn properties_from(dict: &Bound<'_, PyDict>) -> PyResult<DocProperties> {
    let mut properties = DocProperties::new();
    if let Some(value) = opt_string(dict, "title")? {
        properties = properties.set_title(value);
    }
    if let Some(value) = opt_string(dict, "subject")? {
        properties = properties.set_subject(value);
    }
    if let Some(value) = opt_string(dict, "author")? {
        properties = properties.set_author(value);
    }
    if let Some(value) = opt_string(dict, "description")? {
        properties = properties.set_comment(value);
    }
    if let Some(value) = opt_string(dict, "keywords")? {
        properties = properties.set_keywords(value);
    }
    Ok(properties)
}

fn write_sheets(specs: &[SheetSpec], properties: Option<&DocProperties>) -> Result<Vec<u8>, XlsxError> {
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
    if let Some(properties) = properties {
        workbook.set_properties(properties);
    }
    for spec in specs {
        let worksheet = workbook.add_worksheet();
        worksheet.set_name(&spec.name)?;
        if let Some(footer) = &spec.footer {
            // Excel footer sections use &L/&C/&R markers; escape literal ampersands.
            worksheet.set_footer(format!("&C{}", footer.replace('&', "&&")));
        }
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
        let spanner_row = row;
        let mut has_spanners = false;
        for (start, span, label) in &spec.spanners {
            let first = *start as u16;
            if *span > 1 {
                worksheet.merge_range(spanner_row, first, spanner_row, (*start + *span - 1) as u16, label, &header_format)?;
            } else {
                worksheet.write_string_with_format(spanner_row, first, label, &header_format)?;
            }
            has_spanners = true;
        }
        if has_spanners {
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
        let overrides: Vec<((usize, usize), Format)> = spec
            .cell_formats
            .iter()
            .map(|(row, col, number_format)| {
                let base = if spec.total_rows.get(*row).copied().unwrap_or(false) {
                    &total_format
                } else {
                    &base_format
                };
                ((*row, *col), column_format(base, Some(number_format)))
            })
            .collect();
        let style_formats: Vec<((usize, usize), Format)> = spec
            .style_overrides
            .iter()
            .map(|(row, col, style_index)| {
                let style = &spec.cell_styles[*style_index];
                let mut format = column_format(&base_format, spec.number_formats.get(*col).and_then(Option::as_ref));
                if spec.total_rows.get(*row).copied().unwrap_or(false) {
                    format = format.set_border_top(FormatBorder::Thin);
                }
                if style.bold {
                    format = format.set_bold();
                }
                if style.italic {
                    format = format.set_italic();
                }
                if let Some(color) = style.color {
                    format = format.set_font_color(Color::RGB(color));
                }
                if let Some(background) = style.background {
                    format = format.set_background_color(Color::RGB(background));
                }
                ((*row, *col), format)
            })
            .collect();
        for (index, values) in spec.rows.iter().enumerate() {
            let is_total = spec.total_rows.get(index).copied().unwrap_or(false);
            for (col, cell) in values.iter().enumerate() {
                let overridden = overrides
                    .iter()
                    .find(|((row_index, column_index), _)| *row_index == index && *column_index == col)
                    .map(|(_, format)| format);
                let styled = style_formats
                    .iter()
                    .find(|((row_index, column_index), _)| *row_index == index && *column_index == col)
                    .map(|(_, format)| format);
                let format = match (styled, overridden, is_total) {
                    (Some(format), _, _) => format,
                    (None, Some(format), _) => format,
                    (None, None, true) => &totals[col],
                    (None, None, false) => &normal[col],
                };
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
                    Cell::Date {
                        year,
                        month,
                        day,
                        time,
                    } => {
                        let mut datetime = ExcelDateTime::from_ymd(*year, *month, *day)?;
                        if let Some((hour, minute, second)) = time {
                            datetime = datetime.and_hms(*hour, *minute, *second)?;
                        }
                        worksheet.write_datetime_with_format(row, column, &datetime, format)?;
                    }
                }
                widths[col] = widths[col].max(cell.text_len());
            }
            row += 1;
        }
        for bar in &spec.data_bars {
            let rule = ConditionalFormatDataBar::new()
                .set_minimum(ConditionalFormatType::Number, bar.min)
                .set_maximum(ConditionalFormatType::Number, bar.max)
                .set_fill_color(Color::RGB(0x0A2F46));
            worksheet.add_conditional_format(
                header_row + 1 + bar.first_row as u32,
                bar.column as u16,
                header_row + 1 + bar.last_row as u32,
                bar.column as u16,
                &rule,
            )?;
        }
        for (col, width) in widths.iter().enumerate() {
            let min = spec.width_mins.get(col).copied().unwrap_or(10);
            let max = spec.width_maxes.get(col).copied().unwrap_or(50);
            let computed = (*width as u32 + 2).clamp(min, max) as f64;
            let final_width = match spec.width_specs.get(col).and_then(Option::as_ref) {
                Some(text) if text.ends_with("ch") => text[..text.len() - 2].parse::<f64>().unwrap_or(computed),
                Some(text) if text.ends_with('%') => text[..text.len() - 1]
                    .parse::<f64>()
                    .map(|pct| computed * pct / 100.0)
                    .unwrap_or(computed),
                _ => computed,
            };
            worksheet.set_column_width(col as u16, final_width)?;
        }
        if !spec.header.is_empty() {
            if spec.repeat_header {
                let first = if has_spanners { spanner_row } else { header_row };
                worksheet.set_repeat_rows(first, header_row)?;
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
#[pyo3(signature = (sheets, properties=None))]
fn write_workbook(sheets: &Bound<'_, PyList>, properties: Option<&Bound<'_, PyDict>>) -> PyResult<Vec<u8>> {
    let specs = parse_sheets(sheets)?;
    let properties = match properties {
        Some(dict) => Some(properties_from(dict)?),
        None => None,
    };
    write_sheets(&specs, properties.as_ref()).map_err(|error| PyValueError::new_err(format!("XLSX write failed: {error}")))
}

#[pymodule]
fn isis_report_core(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(write_workbook, module)?)?;
    // Capability flags: the Python side only sends data when they are set.
    module.add("supports_cell_styles", true)?;
    module.add("supports_date_cells", true)?;
    module.add("supports_data_bars", true)?;
    module.add("supports_width_specs", true)?;
    module.add("supports_spanners", true)?;
    module.add("supports_workbook_properties", true)?;
    module.add("supports_print_footer", true)?;
    Ok(())
}
