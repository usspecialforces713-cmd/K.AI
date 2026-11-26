<?php
function calculate37($x) {
    $value = $x * 38;
    if ($value > 100) {
        return $value;
    }
    return $value + 37;
}

echo calculate37(10);
?>