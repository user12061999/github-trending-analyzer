"""Synthetic GitHub results and relevance judgments fixed before tuning Discovery."""

PROFILE = 'Unity, C#, Luna Playworks, playable ads, tối ưu dung lượng và kiểm thử'

# Repository slug, search excerpt, README excerpt. Input order is shared by all cases.
CORPUS = [
    ('game-starter', 'Unity Luna Playworks playable ads template', 'Sample gameplay and a demo scene for new authors.'),
    ('pages', 'Web UI examples and guides', 'A collection of HTML and CSS components for landing pages.'),
    ('runner', 'Python task automation', 'Install a simple workflow scheduler for command line jobs.'),
    ('gallery', 'Unity playable ads examples', 'Sample levels for a physics game, with project setup instructions.'),
    ('events', 'Unity analytics for playable ads', 'Playworks event tracking examples for clicks and impressions.'),
    ('observatory', 'Unity editor extension', 'Asset size breakdown and a build report grouped by file type.'),
    ('browser-kit', 'Python browser automation using Playwright', 'Web UI testing with Playwright, fixtures and screenshots.'),
    ('packer', 'Unity texture compression utilities', 'Optimize textures and reduce build size before exporting playable ads.'),
    ('column-store', 'Columnar file reader', 'Use Python to read Parquet files without a database server.'),
    ('ad-layout', 'Interactive end card builder for Unity', 'Add a CTA button to a Luna Playworks playable ad.'),
    ('runtime', 'Unity WebGL diagnostics', 'Capture FPS and memory usage to measure runtime performance.'),
    ('automation', 'Unity build pipeline', 'Automate Playworks export with the command line CLI in CI.'),
    ('soundbank', 'Unity audio compression', 'Reduce the size of music and audio clips for mobile games.'),
    ('motion', 'Tween animation for Unity', 'Examples using DOTween in a Playworks project.'),
    ('inspector', 'Remote debugging for HTML5 playable ads', 'Test the exported Unity build in a mobile browser.'),
    ('conversion', 'Unity Playworks compiler diagnostics', 'Diagnose unsupported code and export errors.'),
    ('converter', 'Image processing toolkit', 'Compress PNG files and convert images to WebP in Python.'),
    ('staging', 'Database migration for PostgreSQL', 'Version SQL migrations with reversible scripts.'),
    ('files', 'Go command line tools', 'Find duplicate files and generate a report for each directory.'),
    ('metrics', 'Prometheus monitoring for Docker containers', 'Collect CPU and memory metrics and export dashboards.'),
    ('jobs', 'Background tasks and queues', 'A Redis-backed task queue for Python workers.'),
    ('server', 'Node.js HTTP server', 'Examples for route handling and JSON API responses.'),
    ('sandbox', 'Testing utilities for JavaScript', 'Run browser tests from a terminal with a single command.'),
    ('visuals', 'TypeScript chart library for React', 'Interactive charts for data visualization on the web.'),
    ('workers', 'Distributed queue for Go', 'Simple background jobs with a database backend.'),
    ('bridge', 'C# serialization library', 'Read and write CSV files and export tables as JSON.'),
    ('web-tests', 'API testing framework', 'Mock HTTP requests in Node.js integration tests.'),
    ('textures', 'Asset browser for Unity', 'Browse assets, preview textures and inspect materials in the editor.'),
]

# Group, language, user request, acceptable repository, why it qualifies.
CASES = [
    ('Unity', 'vi', 'Tối ưu dung lượng texture khi xuất playable ads bằng Unity và Luna', 'packer', 'Nén texture khi xuất game.'),
    ('Unity', 'en', 'Unity asset size breakdown and build report', 'observatory', 'Báo cáo dung lượng theo loại file.'),
    ('Unity', 'vi', 'Theo dõi sự kiện quảng cáo tương tác với Playworks', 'events', 'Theo dõi lượt nhấp và hiển thị.'),
    ('Unity', 'en', 'Interactive end card and CTA for Unity playable ads', 'ad-layout', 'Tạo nút CTA cuối quảng cáo.'),
    ('Unity', 'vi', 'Đo hiệu năng và bộ nhớ Unity WebGL', 'runtime', 'Đo FPS và bộ nhớ khi chạy.'),
    ('Unity', 'en', 'Automate Unity Playworks export from command line', 'automation', 'Xuất Playworks qua CLI.'),
    ('Unity', 'vi', 'Nén âm thanh để giảm dung lượng game Unity', 'soundbank', 'Giảm dung lượng clip âm thanh.'),
    ('Unity', 'en', 'DOTween animation for Luna Playworks', 'motion', 'Ví dụ DOTween trong Playworks.'),
    ('Unity', 'vi', 'Gỡ lỗi từ xa trên trình duyệt cho playable ads HTML5', 'inspector', 'Debug bản HTML5 trên trình duyệt.'),
    ('Unity', 'en', 'Unity Playworks compiler errors during export', 'conversion', 'Chẩn đoán lỗi biên dịch khi xuất.'),
    ('Other', 'vi', 'Tìm công cụ tự động hóa kiểm thử giao diện web với Playwright và Python', 'browser-kit', 'Kiểm thử web bằng Playwright Python.'),
    ('Other', 'en', 'Read Parquet files in Python', 'column-store', 'Đọc Parquet trực tiếp.'),
    ('Other', 'vi', 'Nén ảnh PNG và chuyển sang WebP bằng Python', 'converter', 'Đổi PNG thành WebP.'),
    ('Other', 'en', 'PostgreSQL database migrations', 'staging', 'Di chuyển lược đồ có thể hoàn tác.'),
    ('Other', 'vi', 'Tìm tệp trùng lặp bằng Go', 'files', 'Liệt kê tệp trùng.'),
    ('Other', 'en', 'Monitor Docker containers using Prometheus', 'metrics', 'Đo tài nguyên của container.'),
    ('Other', 'vi', 'Hàng đợi tác vụ chạy nền với Redis và Python', 'jobs', 'Hàng đợi Redis có worker Python.'),
    ('Other', 'en', 'React charts for data visualization with TypeScript', 'visuals', 'Biểu đồ React dùng TypeScript.'),
    ('Other', 'vi', 'Chuyển đổi tệp CSV sang JSON trong C#', 'bridge', 'Đọc CSV và xuất JSON trong C#.'),
    ('Other', 'en', 'Mock HTTP requests in Node.js API tests', 'web-tests', 'Giả lập HTTP cho Node.js.'),
]
