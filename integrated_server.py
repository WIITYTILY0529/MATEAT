"""Authenticated agent server with the new prototype UI."""
import argparse
import uvicorn
from integration_api import create_app


def run(host='0.0.0.0',port=3000):
    uvicorn.run(create_app(),host=host,port=port,log_level='info',access_log=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=3000)
    args=parser.parse_args()
    run('127.0.0.1',args.port)
