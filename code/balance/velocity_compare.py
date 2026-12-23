"""Проверка 10 440 пар и всех прежних успехов Settle."""
from settle_compare import compare
from velocity import Settle, Velocity


if __name__ == '__main__':
    compare('settle','velocity',Settle,Velocity)
