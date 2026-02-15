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
  
  return new Promise((resolve, reject) => {
    server.on('error', (err: NodeJS.ErrnoException) => {
      if (err.code === 'EADDRINUSE') {
        console.error(`Port ${port} is already in use. Trying ${port + 1}...`);
        server.listen(port + 1, () => {
          console.log(`HTTP server running on port ${port + 1}`);
          resolve();
        });
      } else {
        reject(err);
      }
    });
    
    server.listen(port, () => {
      console.log(`HTTP server running on port ${port}`);
      resolve();
    });
  });
}