import http from 'http';

export async function startHttpServer(port: number): Promise<void> {
  const server = http.createServer(async (req, res) => {
    if (req.url === '/health') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    
    res.writeHead(404);
    res.end('Not Found');
  });
  
  server.listen(port, () => {
    console.log(`HTTP server running on port ${port}`);
  });
}