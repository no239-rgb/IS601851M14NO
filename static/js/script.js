// Shared helpers for the page scripts.

// Turn an API error response into readable text.
// FastAPI returns `detail` as a string for HTTPException errors (e.g. 400, 401),
// but as a list of objects for 422 validation errors; passing that list to
// `new Error()` is what showed "[object Object]".
function apiErrorMessage(data, fallback) {
    const detail = data && data.detail;
    if (typeof detail === 'string' && detail) {
        return detail;
    }
    if (Array.isArray(detail) && detail.length) {
        return detail
            .map(item => String((item && item.msg) || item).replace(/^Value error, /, ''))
            .join('. ');
    }
    return fallback;
}
