// Package mechbase is a hand-written Go SDK for the Mechbase API.
package mechbase

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"net/url"
	"strings"
	"time"
)

// userAgent identifies this SDK in API requests.
const userAgent = "mechbase-go/0.2"

// DefaultBaseURL is the hosted Mechbase service. Pass a different URL to New
// for self-hosted installations.
const DefaultBaseURL = "https://app.mechbase.io"

// Client is the top-level Mechbase API client.
type Client struct {
	token   string
	baseURL string
	http    *http.Client
}

// Option configures a Client.
type Option func(*Client)

// WithHTTPClient sets a custom *http.Client.
func WithHTTPClient(h *http.Client) Option {
	return func(c *Client) { c.http = h }
}

// WithTimeout sets the underlying http.Client timeout.
func WithTimeout(d time.Duration) Option {
	return func(c *Client) {
		if c.http == nil {
			c.http = &http.Client{}
		}
		c.http.Timeout = d
	}
}

// New creates a new Mechbase Client. Pass an empty baseURL to use DefaultBaseURL.
func New(token, baseURL string, opts ...Option) *Client {
	if baseURL == "" {
		baseURL = DefaultBaseURL
	}
	c := &Client{
		token:   token,
		baseURL: strings.TrimRight(baseURL, "/"),
		http:    &http.Client{Timeout: 30 * time.Second},
	}
	for _, o := range opts {
		o(c)
	}
	return c
}

// ForInstallation returns a handle scoped to one installation.
func (c *Client) ForInstallation(id int) *Installation_ {
	return &Installation_{
		client:            c,
		ID:                id,
		Assets:            &Assets{client: c, iid: id},
		MeasurementPoints: &MeasurementPoints{client: c, iid: id},
		Measurements:      &Measurements{client: c, iid: id},
		Routes:            &Routes{client: c, iid: id},
		Sections:          &Sections{client: c, iid: id},
		Zones:             &Zones{client: c, iid: id},
		Findings:          &Findings{client: c, iid: id},
		Exports:           &Exports{client: c, iid: id},
		Comments:          &Comments{client: c, iid: id},
		Documents:         &Documents{client: c, iid: id},
		AssetTypes:        &AssetTypes{client: c, iid: id},
		AlarmRules:        &AlarmRules{client: c, iid: id},
		Devices:           &Devices{client: c, iid: id},
		Sources:           &Sources{client: c, iid: id},
		WorkOrders:        &WorkOrders{client: c, iid: id},
		Attachments:       &Attachments{client: c, iid: id},
	}
}

// Installation_ groups installation-scoped resources. (Trailing underscore avoids
// colliding with the Installation model.)
type Installation_ struct {
	client            *Client
	ID                int
	Assets            *Assets
	MeasurementPoints *MeasurementPoints
	Measurements      *Measurements
	Routes            *Routes
	Sections          *Sections
	Zones             *Zones
	Findings          *Findings
	Exports           *Exports
	Comments          *Comments
	Documents         *Documents
	AssetTypes        *AssetTypes
	AlarmRules        *AlarmRules
	Devices           *Devices
	Sources           *Sources
	WorkOrders        *WorkOrders
	Attachments       *Attachments
}

// LegacyRedirects lists legacy-URL to measurement-point redirects.
func (i *Installation_) LegacyRedirects(ctx context.Context) (*LegacyRedirects, error) {
	var out LegacyRedirects
	if err := i.client.doJSON(ctx, http.MethodGet, pathf(i.ID, "/legacy-redirects"), nil, nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// RevokeToken revokes the client's current API token.
func (c *Client) RevokeToken(ctx context.Context) error {
	return c.doJSON(ctx, http.MethodPost, "/api/auth/token/revoke", nil, nil, nil)
}

// addPhoto posts a multipart photo (field "file", optional "uuid") to path.
func (c *Client) addPhoto(ctx context.Context, path, filename string, file io.Reader, photoUUID string, extra map[string]string) (*FileAttachment, error) {
	if filename == "" {
		filename = "photo.jpg"
	}
	fields := map[string]string{}
	for k, v := range extra {
		fields[k] = v
	}
	if photoUUID != "" {
		fields["uuid"] = photoUUID
	}
	var out FileAttachment
	if err := c.doMultipart(ctx, path, fields, []filePart{{Field: "file", Filename: filename, Reader: file}}, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// Me returns the authenticated user and accessible installations.
func (c *Client) Me(ctx context.Context) (*Me, error) {
	var out Me
	if err := c.doJSON(ctx, http.MethodGet, "/api/me/", nil, nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// pathf builds an installation-scoped API path.
func pathf(iid int, suffix string) string {
	return fmt.Sprintf("/api/installations/%d%s", iid, suffix)
}

// doJSON performs an API request with optional JSON body and query params and
// decodes the JSON response into out (pass nil to discard).
func (c *Client) doJSON(ctx context.Context, method, path string, query url.Values, body any, out any) error {
	return c.doJSONH(ctx, method, path, query, nil, body, out)
}

// doJSONH is doJSON with extra request headers (e.g. X-Idempotency-Key).
func (c *Client) doJSONH(ctx context.Context, method, path string, query url.Values, headers map[string]string, body any, out any) error {
	_, err := c.doJSONStatus(ctx, method, path, query, headers, body, out)
	return err
}

// doJSONStatus is doJSONH that also returns the status code, for creates that
// answer 201 or 200.
func (c *Client) doJSONStatus(ctx context.Context, method, path string, query url.Values, headers map[string]string, body any, out any) (int, error) {
	var reader io.Reader
	if body != nil {
		buf, err := json.Marshal(body)
		if err != nil {
			return 0, fmt.Errorf("mechbase: marshal body: %w", err)
		}
		reader = bytes.NewReader(buf)
	}
	req, err := c.newRequest(ctx, method, path, query, reader)
	if err != nil {
		return 0, err
	}
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	return c.doStatus(req, out)
}

// doMultipart performs a multipart POST. fields are form fields; files are
// streamed parts. Decodes the JSON response into out.
type filePart struct {
	Field    string
	Filename string
	Reader   io.Reader
}

func (c *Client) doMultipart(ctx context.Context, path string, fields map[string]string, files []filePart, out any) error {
	return c.doMultipartH(ctx, path, nil, fields, files, out)
}

// doMultipartH is doMultipart with extra request headers (e.g. X-Idempotency-Key).
func (c *Client) doMultipartH(ctx context.Context, path string, headers map[string]string, fields map[string]string, files []filePart, out any) error {
	var buf bytes.Buffer
	mw := multipart.NewWriter(&buf)
	for k, v := range fields {
		if err := mw.WriteField(k, v); err != nil {
			return fmt.Errorf("mechbase: multipart field: %w", err)
		}
	}
	for _, f := range files {
		w, err := mw.CreateFormFile(f.Field, f.Filename)
		if err != nil {
			return fmt.Errorf("mechbase: multipart file: %w", err)
		}
		if _, err := io.Copy(w, f.Reader); err != nil {
			return fmt.Errorf("mechbase: multipart copy: %w", err)
		}
	}
	if err := mw.Close(); err != nil {
		return fmt.Errorf("mechbase: multipart close: %w", err)
	}
	req, err := c.newRequest(ctx, http.MethodPost, path, nil, &buf)
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", mw.FormDataContentType())
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	return c.do(req, out)
}

// idempotencyHeaders returns the X-Idempotency-Key header map, or nil when key
// is empty so the request stays byte-for-byte unchanged.
func idempotencyHeaders(key string) map[string]string {
	if key == "" {
		return nil
	}
	return map[string]string{"X-Idempotency-Key": key}
}

func (c *Client) newRequest(ctx context.Context, method, path string, query url.Values, body io.Reader) (*http.Request, error) {
	u := c.baseURL + path
	if len(query) > 0 {
		u += "?" + query.Encode()
	}
	req, err := http.NewRequestWithContext(ctx, method, u, body)
	if err != nil {
		return nil, fmt.Errorf("mechbase: build request: %w", err)
	}
	if c.token != "" {
		req.Header.Set("Authorization", "Bearer "+c.token)
	}
	req.Header.Set("User-Agent", userAgent)
	req.Header.Set("Accept", "application/json")
	return req, nil
}

func (c *Client) do(req *http.Request, out any) error {
	_, err := c.doStatus(req, out)
	return err
}

func (c *Client) doStatus(req *http.Request, out any) (int, error) {
	resp, err := c.http.Do(req)
	if err != nil {
		return 0, fmt.Errorf("mechbase: http do: %w", err)
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		return resp.StatusCode, fmt.Errorf("mechbase: read body: %w", err)
	}
	if resp.StatusCode == http.StatusNoContent {
		return resp.StatusCode, nil
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return resp.StatusCode, newAPIError(resp.StatusCode, raw)
	}
	if out == nil || len(raw) == 0 {
		return resp.StatusCode, nil
	}
	if err := json.Unmarshal(raw, out); err != nil {
		return resp.StatusCode, fmt.Errorf("mechbase: decode response: %w", err)
	}
	return resp.StatusCode, nil
}

func newAPIError(status int, raw []byte) *APIError {
	detail := string(raw)
	var maybe map[string]any
	if json.Unmarshal(raw, &maybe) == nil {
		if d, ok := maybe["detail"].(string); ok {
			detail = d
		}
	}
	return &APIError{Status: status, Detail: detail, Body: raw}
}

// listEnvelope is the standard paginated wrapper.
type listEnvelope[T any] struct {
	Items  []T `json:"items"`
	Total  int `json:"total"`
	Limit  int `json:"limit"`
	Offset int `json:"offset"`
}

// addPaging applies limit/offset to a query if non-zero.
func addPaging(q url.Values, limit, offset int) {
	if limit > 0 {
		q.Set("limit", fmt.Sprintf("%d", limit))
	}
	if offset > 0 {
		q.Set("offset", fmt.Sprintf("%d", offset))
	}
}
