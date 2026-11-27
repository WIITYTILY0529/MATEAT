"""Compatibility entry point for the integrated server."""
import argparse
from integrated_server import run

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=3000)
    args=parser.parse_args()
    run('127.0.0.1',args.port)
