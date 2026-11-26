<?php
function calculate62($x) {
    $value = $x * 63;
    if ($value > 100) {
        return $value;
    }
    return $value + 62;
}

echo calculate62(10);
?>